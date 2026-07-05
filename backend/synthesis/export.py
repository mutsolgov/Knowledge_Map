"""Export functionality — PDF, Markdown, JSON-LD reports."""

import json
import logging
from datetime import datetime
from typing import Optional

from models.schemas import SearchResponse

logger = logging.getLogger(__name__)


def export_to_markdown(response: SearchResponse, title: str = None) -> str:
    """Export search response to Markdown format."""
    title = title or f"Отчёт по запросу: {response.query}"
    
    md = f"# {title}\n\n"
    md += f"**Дата:** {datetime.now().strftime('%d.%m.%Y %H:%M')}\n\n"
    md += f"**Запрос:** {response.query}\n\n"
    md += f"**Найдено результатов:** {response.total_results}\n\n"
    md += f"**Время обработки:** {response.processing_time:.2f} сек.\n\n"
    md += "---\n\n"
    
    if response.answer:
        md += "## Синтезированный ответ\n\n"
        md += response.answer + "\n\n"
        md += "---\n\n"
    
    if response.results:
        md += "## Найденные источники\n\n"
        for i, r in enumerate(response.results, 1):
            md += f"### {i}. {r.title}\n\n"
            if r.source:
                md += f"**Источник:** {r.source}\n\n"
            if r.year:
                md += f"**Год:** {r.year}\n\n"
            if r.doc_type:
                md += f"**Тип:** {r.doc_type}\n\n"
            md += f"**Релевантность:** {r.score:.2f}\n\n"
            md += f"{r.text[:500]}...\n\n"
            md += "---\n\n"
    
    return md


def export_to_jsonld(response: SearchResponse) -> dict:
    """Export search response to JSON-LD format."""
    return {
        "@context": {
            "@vocab": "https://schema.org/",
            "knowledge": "https://scientific-klubok.ru/ontology/",
        },
        "@type": "SearchResultsPage",
        "query": response.query,
        "numberOfItems": response.total_results,
        "dateCreated": datetime.now().isoformat(),
        "description": response.answer[:500] if response.answer else "",
        "itemListElement": [
            {
                "@type": "ScholarlyArticle",
                "position": i + 1,
                "name": r.title,
                "url": r.source,
                "datePublished": str(r.year) if r.year else None,
                "genre": r.doc_type,
                "relevanceScore": r.score,
                "abstract": r.text[:300],
            }
            for i, r in enumerate(response.results)
        ],
    }
