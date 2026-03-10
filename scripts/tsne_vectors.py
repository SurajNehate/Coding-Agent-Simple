import numpy as np
import matplotlib.pyplot as plt
from sklearn.manifold import TSNE

# Qdrant example
from qdrant_client import QdrantClient

client = QdrantClient(url="http://localhost:6333")
pts, _ = client.scroll(
    collection_name="coding_agent_docs",
    with_vectors=True,
    with_payload=True,
    limit=1000
)

vecs, labels = [], []
for p in pts:
    if p.vector is None:
        continue
    vecs.append(p.vector)
    payload = p.payload or {}
    labels.append(str(payload.get("source", "unknown")))

X = np.array(vecs, dtype=float)
Y = TSNE(n_components=2, perplexity=30, random_state=42).fit_transform(X)

plt.figure(figsize=(10,7))
plt.scatter(Y[:,0], Y[:,1], s=10, alpha=0.7)
plt.title("t-SNE of Vector Embeddings")
plt.xlabel("TSNE-1")
plt.ylabel("TSNE-2")
plt.show()
