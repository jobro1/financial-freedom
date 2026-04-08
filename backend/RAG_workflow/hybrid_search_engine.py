from sentence_transformers import SentenceTransformer
import semantic_vector_search as svs
import keyword_based_search as kbs

model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")

def reciprocal_rank_fusion():
    """
    Combineert resultaten van Semantic en BM25 op basis van hun rangschikking.
    """
