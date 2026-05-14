import chromadb
from candor.models.resume import ParsedResume, ResumeSpan


class ResumeVectorStore:
    def __init__(self, run_id: str):
        self._client = chromadb.EphemeralClient()
        self._collection = self._client.create_collection(name=f"resume_{run_id}")

    def index(self, resume: ParsedResume) -> None:
        if not resume.spans:
            return
        self._collection.add(
            ids=[s.id for s in resume.spans],
            documents=[s.text for s in resume.spans],
            metadatas=[{"section": s.section, **s.metadata} for s in resume.spans],
        )

    def query(self, claim: str, n_results: int = 3) -> list[ResumeSpan]:
        results = self._collection.query(query_texts=[claim], n_results=min(n_results, self._collection.count()))
        spans = []
        for i, doc_id in enumerate(results["ids"][0]):
            meta = results["metadatas"][0][i]
            spans.append(ResumeSpan(
                id=doc_id,
                section=meta.pop("section", ""),
                text=results["documents"][0][i],
                metadata=meta,
            ))
        return spans
