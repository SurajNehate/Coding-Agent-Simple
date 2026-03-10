"""RAG (Retrieval Augmented Generation) system with Qdrant."""
import os
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()

from langchain_community.document_loaders import PyPDFLoader, TextLoader, DirectoryLoader
try:
    from langchain_chroma import Chroma
except Exception:
    from langchain_community.vectorstores import Chroma
try:
    from langchain_huggingface import HuggingFaceEmbeddings
except Exception:
    from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.http import models


class RAGSystem:
    """RAG system for document retrieval using Qdrant vector database (Docker)."""
    
    def __init__(
        self,
        collection_name: str = "coding_agent_docs",
        persist_directory: str = None  # Deprecated
    ):
        """Initialize RAG system with Qdrant."""
        self.collection_name = collection_name
        
        # Initialize embeddings
        model_name = "sentence-transformers/all-MiniLM-L6-v2"
        model_kwargs = {'device': 'cpu'}
        encode_kwargs = {'normalize_embeddings': True}
        self.embeddings = HuggingFaceEmbeddings(
            model_name=model_name,
            model_kwargs=model_kwargs,
            encode_kwargs=encode_kwargs
        )

        # Prefer explicit Qdrant URL. If not configured, fallback to Chroma in-memory.
        qdrant_url = os.getenv("QDRANT_URL")
        api_key = os.getenv("QDRANT_API_KEY")
        self.client = None
        self.vector_store = None

        if qdrant_url:
            try:
                self.client = QdrantClient(url=qdrant_url, api_key=api_key)
                print(f"Connected to Qdrant at {qdrant_url}")

                # Ensure collection exists
                if not self.client.collection_exists(self.collection_name):
                    self.client.create_collection(
                        collection_name=self.collection_name,
                        vectors_config=models.VectorParams(
                            size=384,  # miniLM-L6-v2 dimension
                            distance=models.Distance.COSINE
                        )
                    )

                # Initialize LangChain Wrapper
                self.vector_store = QdrantVectorStore(
                    client=self.client,
                    collection_name=self.collection_name,
                    embedding=self.embeddings,
                )
                self.mode = "qdrant"
            except Exception as e:
                print(f"Warning: Could not connect to Qdrant at {qdrant_url}: {e}")
                self._init_chroma_fallback()
        else:
            self._init_chroma_fallback()

        # Text splitter for chunking documents
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
        )

        # Auto-seed local in-memory fallback so RAG can work immediately in UI mode.
        if self.mode == "chroma-in-memory":
            self._auto_seed_chroma_from_docs()
    
    def load_documents_from_directory(
        self,
        directory: str,
        file_types: List[str] = [".txt", ".pdf", ".md"]
    ) -> List[Document]:
        """Load documents from a directory."""
        documents = []
        
        for file_type in file_types:
            glob_pattern = f"**/*{file_type}"
            if file_type == ".pdf":
                loader = DirectoryLoader(
                    directory,
                    glob=glob_pattern,
                    loader_cls=PyPDFLoader
                )
            else:
                loader = DirectoryLoader(
                    directory,
                    glob=glob_pattern,
                    loader_cls=TextLoader
                )
            
            try:
                docs = loader.load()
                documents.extend(docs)
            except Exception as e:
                print(f"Error loading {file_type} files: {e}")
        
        return documents
    
    def add_documents(self, documents: List[Document]) -> List[str]:
        """Add documents to the vector store."""
        if not self.vector_store:
            return []

        # Drop empty docs to avoid generating empty chunks.
        documents = [d for d in documents if getattr(d, "page_content", "").strip()]
        if not documents:
            return []

        # Split documents into chunks
        chunks = self.text_splitter.split_documents(documents)
        
        if not chunks:
            return []

        try:
            if self.mode == "chroma-in-memory":
                texts = [c.page_content for c in chunks]
                metadatas = [c.metadata for c in chunks]
                ids = [f"{self.collection_name}-{i}" for i in range(len(chunks))]
                self.vector_store.add_texts(texts=texts, metadatas=metadatas, ids=ids)
                print(f"Added {len(chunks)} document chunks to {self.mode}")
                return ids

            ids = self.vector_store.add_documents(chunks)
            if ids is None:
                # Some vector backends may not return IDs.
                ids = [f"{self.collection_name}-{i}" for i in range(len(chunks))]
            print(f"Added {len(chunks)} document chunks to {self.mode}")
            return ids
        except Exception as e:
            print(f"Error adding documents to {self.mode}: {e}")
            return []
    
    def add_text(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> str:
        """Add a single text to the vector store."""
        if not self.vector_store:
            return ""
        
        doc = Document(page_content=text, metadata=metadata or {})
        ids = self.add_documents([doc])
        return ids[0] if ids else ""
    
    def search(
        self,
        query: str,
        k: int = 5,
        filter: Optional[Dict[str, Any]] = None
    ) -> List[Document]:
        """Search for relevant documents."""
        if not self.vector_store:
            return []

        try:
            return self.vector_store.similarity_search(query, k=k, filter=filter)
        except Exception as e:
            print(f"Error searching {self.mode}: {e}")
            return []

    def get_context_for_query(
        self,
        query: str,
        k: int = 3,
        max_chars: int = 2000
    ) -> str:
        """Get formatted context for a query."""
        results = self.search(query, k=k)
        
        context_parts = []
        total_chars = 0
        
        for doc in results:
            content = doc.page_content
            if total_chars + len(content) > max_chars:
                # Truncate to fit
                remaining = max_chars - total_chars
                content = content[:remaining] + "..."
                context_parts.append(content)
                break
            
            context_parts.append(content)
            total_chars += len(content)
        
        return "\n\n---\n\n".join(context_parts)
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the index."""
        if self.mode == "qdrant" and self.vector_store and self.client:
            try:
                count = self.client.count(self.collection_name).count
                return {
                    "collection_name": self.collection_name,
                    "document_count": count,
                    "status": "available",
                    "type": "qdrant"
                }
            except Exception as e:
                 return {
                    "collection_name": self.collection_name,
                    "document_count": 0,
                    "status": "error",
                    "error": str(e)
                }

        if self.mode == "chroma-in-memory" and self.vector_store:
            try:
                count = self.vector_store._collection.count()
                return {
                    "collection_name": self.collection_name,
                    "document_count": count,
                    "status": "available",
                    "type": self.mode,
                }
            except Exception as e:
                return {
                    "collection_name": self.collection_name,
                    "document_count": 0,
                    "status": "error",
                    "error": str(e),
                    "type": self.mode,
                }

        return {
            "collection_name": self.collection_name,
            "document_count": 0,
            "status": "available" if self.vector_store else "unavailable",
            "type": self.mode
        }

    def _init_chroma_fallback(self) -> None:
        """Initialize process-local Chroma in-memory vector store."""
        try:
            self.vector_store = Chroma(
                collection_name=self.collection_name,
                embedding_function=self.embeddings,
            )
            self.mode = "chroma-in-memory"
            print("Using Chroma in-memory vector fallback (process-local).")
        except Exception as e:
            print(f"Warning: Could not initialize Chroma in-memory fallback: {e}")
            self.vector_store = None
            self.mode = "unavailable"

    def _auto_seed_chroma_from_docs(self, docs_dir: str = "data/documents") -> None:
        """Load and index local docs automatically when using Chroma fallback."""
        if self.mode != "chroma-in-memory" or not self.vector_store:
            return
        try:
            existing = self.vector_store._collection.count()
            if existing > 0:
                return
            if not os.path.isdir(docs_dir):
                return
            documents = self.load_documents_from_directory(docs_dir)
            ids = self.add_documents(documents)
            print(
                f"Auto-seeded Chroma fallback from '{docs_dir}': "
                f"{len(documents)} docs, {len(ids)} chunks."
            )
            print("Equivalent manual command: python src/main.py cli init-rag --docs-dir data/documents")
        except Exception as e:
            print(f"Warning: Chroma auto-seed failed: {e}")


# Export singleton instance
rag_system = RAGSystem()
