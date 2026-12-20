import hashlib
import re
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader


PROJECT_DIR = Path(__file__).resolve().parent
PDF_FILES = [
    PROJECT_DIR / "Code_des_Societes_Commerciales_FR.pdf",
    PROJECT_DIR / "Décret_Start_up.pdf",
    PROJECT_DIR / "Loi-RNE.pdf",
]
DB_LOCATION = PROJECT_DIR / "societebot_chroma_db"
BATCH_SIZE = 32

ARTICLE_HEADING = re.compile(
    r"(?im)^[ \t]*(?:Article|Art\.)[ \t]+"
    r"(?:premier|[0-9]+(?:er|e)?(?:[ \t]+(?:bis|ter|quater))?)\b"
)


def extract_pdf_documents(pdf_path):
    reader = PdfReader(str(pdf_path))
    page_documents = []
    current_article = "Non identifié"

    for page_number, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""
        if not page_text.strip():
            continue

        headings = list(ARTICLE_HEADING.finditer(page_text))
        if not headings:
            page_documents.append(
                Document(
                    page_content=page_text,
                    metadata={
                        "document": pdf_path.stem,
                        "source": pdf_path.name,
                        "article": current_article,
                        "page": page_number,
                    },
                )
            )
            continue

        segments = []
        if page_text[:headings[0].start()].strip():
            segments.append((page_text[:headings[0].start()], current_article))

        for index, heading in enumerate(headings):
            end = (
                headings[index + 1].start()
                if index + 1 < len(headings)
                else len(page_text)
            )
            current_article = heading.group(0).strip()
            segments.append((page_text[heading.start():end], current_article))

        for segment, article in segments:
            if segment.strip():
                page_documents.append(
                    Document(
                        page_content=segment,
                        metadata={
                            "document": pdf_path.stem,
                            "source": pdf_path.name,
                            "article": article,
                            "page": page_number,
                        },
                    )
                )

    if not page_documents:
        raise ValueError(
            f"Aucun texte extractible dans {pdf_path.name}. "
            "Vérifiez que le PDF contient du texte sélectionnable."
        )

    return page_documents


def load_pdf_documents():
    missing_files = [path.name for path in PDF_FILES if not path.is_file()]
    if missing_files:
        raise FileNotFoundError(
            "Fichier(s) PDF introuvable(s) dans le dossier du projet : "
            + ", ".join(missing_files)
        )

    documents = []
    for pdf_path in PDF_FILES:
        documents.extend(extract_pdf_documents(pdf_path))
    return documents


def chunk_documents(page_documents):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1200,
        chunk_overlap=150,
        add_start_index=True,
    )
    chunks = []
    for page_document in page_documents:
        chunks.extend(splitter.split_documents([page_document]))
    return chunks


def create_document_ids(documents):
    return [
        hashlib.sha256(
            (
                f"{document.metadata['source']}|{document.metadata['page']}|"
                f"{document.metadata['article']}|"
                f"{document.metadata.get('start_index', 0)}|{document.page_content}"
            ).encode("utf-8")
        ).hexdigest()
        for document in documents
    ]


def create_vector_store():
    return Chroma(
        collection_name="societebot_legal_documents",
        embedding_function=OllamaEmbeddings(model="mxbai-embed-large"),
        persist_directory=str(DB_LOCATION),
    )


def index_documents(vector_store, documents, document_ids):
    stored = vector_store.get(include=["metadatas"])
    stored_ids = set(stored["ids"])
    current_ids = set(document_ids)
    stale_ids = list(stored_ids - current_ids)
    if stale_ids:
        vector_store.delete(ids=stale_ids)

    new_documents = []
    new_ids = []
    for document, document_id in zip(documents, document_ids):
        if document_id not in stored_ids:
            new_documents.append(document)
            new_ids.append(document_id)

    for start in range(0, len(new_documents), BATCH_SIZE):
        end = start + BATCH_SIZE
        # Des lots plus petits évitent une requête d'embedding trop volumineuse.
        vector_store.add_documents(
            documents=new_documents[start:end],
            ids=new_ids[start:end],
        )
        print(f"Indexation : {min(end, len(new_documents))}/{len(new_documents)} chunks")


page_documents = load_pdf_documents()
documents = chunk_documents(page_documents)
document_ids = create_document_ids(documents)
vector_store = create_vector_store()
index_documents(vector_store, documents, document_ids)
retriever = vector_store.as_retriever(search_kwargs={"k": 5})
                        