"""Document parser for PDF, DOCX, PPTX files."""

import os
import re
import logging
import hashlib
from pathlib import Path
from typing import Optional

from models.schemas import DocumentMetadata, DocumentType, Geography

logger = logging.getLogger(__name__)


def parse_pdf(filepath: str) -> tuple[str, int]:
    """Parse PDF file and return text and page count."""
    import fitz  # PyMuPDF

    try:
        doc = fitz.open(filepath)
        text_parts = []
        for page in doc:
            text_parts.append(page.get_text())
        page_count = len(doc)
        doc.close()
        return "\n".join(text_parts), page_count
    except Exception as e:
        logger.error(f"Error parsing PDF {filepath}: {e}")
        return "", 0


def parse_docx(filepath: str) -> tuple[str, int]:
    """Parse DOCX file and return text and estimated page count."""
    from docx import Document

    try:
        doc = Document(filepath)
        text_parts = []
        for para in doc.paragraphs:
            if para.text.strip():
                text_parts.append(para.text)

        # Also extract tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    text_parts.append(row_text)

        full_text = "\n".join(text_parts)
        # Estimate pages (~3000 chars per page)
        page_count = max(1, len(full_text) // 3000)
        return full_text, page_count
    except Exception as e:
        logger.error(f"Error parsing DOCX {filepath}: {e}")
        return "", 0


def parse_doc(filepath: str) -> tuple[str, int]:
    """Parse old .doc file using antiword or textract fallback."""
    try:
        import subprocess
        result = subprocess.run(
            ["antiword", filepath],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0:
            text = result.stdout
            page_count = max(1, len(text) // 3000)
            return text, page_count
    except Exception:
        pass

    # Fallback: try to read as binary and extract text
    try:
        with open(filepath, "rb") as f:
            content = f.read()
        # Simple text extraction from binary
        text = content.decode("utf-8", errors="ignore")
        # Remove non-printable characters
        text = re.sub(r'[^\x20-\x7E\u0400-\u04FF\n\r\t]', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        page_count = max(1, len(text) // 3000)
        return text, page_count
    except Exception as e:
        logger.error(f"Error parsing DOC {filepath}: {e}")
        return "", 0


def parse_pptx(filepath: str) -> tuple[str, int]:
    """Parse PPTX file and return text and slide count."""
    from pptx import Presentation

    try:
        prs = Presentation(filepath)
        text_parts = []
        for slide in prs.slides:
            slide_texts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    slide_texts.append(shape.text)
            if slide_texts:
                text_parts.append("\n".join(slide_texts))

        page_count = len(prs.slides)
        return "\n\n".join(text_parts), page_count
    except Exception as e:
        logger.error(f"Error parsing PPTX {filepath}: {e}")
        return "", 0


def detect_language(text: str) -> str:
    """Detect language of text (ru or en)."""
    try:
        from langdetect import detect
        lang = detect(text[:5000])
        return lang if lang in ("ru", "en") else "ru"
    except Exception:
        # Count Cyrillic vs Latin characters
        cyrillic = len(re.findall(r'[а-яА-ЯёЁ]', text[:5000]))
        latin = len(re.findall(r'[a-zA-Z]', text[:5000]))
        return "ru" if cyrillic >= latin else "en"


def extract_year_from_filename(filename: str) -> Optional[int]:
    """Extract year from filename or path."""
    # Look for 4-digit year (1990-2026)
    years = re.findall(r'(19\d{2}|20[0-2]\d)', filename)
    if years:
        return int(years[-1])  # Take the last found year
    return None


def extract_authors_from_filename(filename: str) -> list[str]:
    """Extract author names from filename patterns."""
    authors = []
    # Pattern: "Surname I.I." or "Фамилия И.И."
    pattern = r'([А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.[А-ЯЁ]\.)'
    matches = re.findall(pattern, filename)
    authors.extend(matches)

    # Pattern: "Surname_FirstName" or similar
    pattern2 = r'([A-Z][a-z]+(?:_[A-Z][a-z]+)?)'
    if not authors:
        matches2 = re.findall(pattern2, filename)
        authors.extend(matches2[:3])  # Max 3 authors from filename

    return authors


def determine_doc_type(filepath: str) -> DocumentType:
    """Determine document type from file path."""
    path_lower = filepath.lower()
    if "обзор" in path_lower:
        return DocumentType.REVIEW
    elif "статья" in path_lower or "статьи" in path_lower:
        return DocumentType.ARTICLE
    elif "доклад" in path_lower:
        return DocumentType.REPORT
    elif "конференц" in path_lower:
        return DocumentType.CONFERENCE
    elif "журнал" in path_lower:
        return DocumentType.JOURNAL
    elif "патент" in path_lower:
        return DocumentType.PATENT
    elif "диссертац" in path_lower:
        return DocumentType.THESIS
    return DocumentType.ARTICLE


def determine_category(filepath: str) -> str:
    """Determine document category from file path."""
    parts = Path(filepath).parts
    for part in parts:
        if part in ["Обзоры", "Статьи", "Доклады", "Материалы конференций", "Журналы"]:
            return part
    return "Другое"


def determine_geography(text: str, filename: str) -> Geography:
    """Determine geography from text content and filename."""
    text_sample = (text[:10000] + " " + filename).lower()

    ru_markers = [
        "россия", "российск", "отечественн", "рф", "ссср",
        "норильск", "кольск", "красноярск", "мурманск",
        "гипроникель", "кгмк", "нн", "печенганикель",
    ]
    foreign_markers = [
        "australia", "canada", "chile", "china", "usa",
        "австралия", "канада", "чили", "китай", "сша",
        "зарубежн", "мировой практик", "международн",
        "caledonia", "каледони", "куба", "бразили",
    ]

    has_ru = any(m in text_sample for m in ru_markers)
    has_foreign = any(m in text_sample for m in foreign_markers)

    if has_ru and has_foreign:
        return Geography.BOTH
    elif has_foreign:
        return Geography.INTERNATIONAL
    return Geography.RUSSIA


def generate_doc_id(filepath: str) -> str:
    """Generate unique document ID."""
    return hashlib.md5(filepath.encode()).hexdigest()[:16]


def parse_document(filepath: str) -> tuple[str, DocumentMetadata]:
    """Parse any supported document and return text + metadata."""
    filepath = str(filepath)
    filename = os.path.basename(filepath)
    ext = os.path.splitext(filename)[1].lower()

    # Parse based on extension
    if ext == ".pdf":
        text, page_count = parse_pdf(filepath)
    elif ext in (".docx",):
        text, page_count = parse_docx(filepath)
    elif ext in (".doc", ".docm"):
        text, page_count = parse_doc(filepath)
    elif ext in (".pptx", ".ppt"):
        text, page_count = parse_pptx(filepath)
    else:
        logger.warning(f"Unsupported file format: {ext} for {filename}")
        return "", DocumentMetadata(
            filename=filename,
            filepath=filepath,
            file_size=os.path.getsize(filepath) if os.path.exists(filepath) else 0
        )

    if not text.strip():
        logger.warning(f"No text extracted from {filename}")

    # Extract metadata
    language = detect_language(text) if text else "ru"
    year = extract_year_from_filename(filepath)
    authors = extract_authors_from_filename(filename)
    doc_type = determine_doc_type(filepath)
    category = determine_category(filepath)
    geography = determine_geography(text, filename) if text else Geography.BOTH

    # Use filename as title (cleaned up)
    title = os.path.splitext(filename)[0]
    # Remove leading numbers and special characters
    title = re.sub(r'^\d+\s*', '', title).strip()

    metadata = DocumentMetadata(
        filename=filename,
        filepath=filepath,
        doc_type=doc_type,
        category=category,
        title=title,
        authors=authors,
        year=year,
        language=language,
        geography=geography,
        file_size=os.path.getsize(filepath) if os.path.exists(filepath) else 0,
        page_count=page_count,
    )

    return text, metadata


def get_supported_files(directory: str) -> list[str]:
    """Recursively find all supported document files in directory."""
    supported_extensions = {".pdf", ".docx", ".doc", ".docm", ".pptx", ".ppt"}
    files = []

    for root, dirs, filenames in os.walk(directory):
        for filename in sorted(filenames):
            ext = os.path.splitext(filename)[1].lower()
            if ext in supported_extensions:
                files.append(os.path.join(root, filename))

    logger.info(f"Found {len(files)} supported files in {directory}")
    return files
