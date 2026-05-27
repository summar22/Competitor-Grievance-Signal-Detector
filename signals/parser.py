from typing import List, Dict, Any
import datetime
import html
from bs4 import BeautifulSoup
from signals.models import Document
from utils.text_utils import clean_text
from utils.logger import logger

def format_timestamp(ts: Any) -> str:
    """
    Standardizes timestamps (floats, strings) to ISO 8601 format.
    """
    if not ts:
        return datetime.datetime.utcnow().isoformat() + "Z"
    
    if isinstance(ts, (int, float)):
        try:
            return datetime.datetime.utcfromtimestamp(ts).isoformat() + "Z"
        except Exception:
            pass
            
    if isinstance(ts, str):
        try:
            # Try to parse standard formats
            # Common RSS format e.g. "Wed, 27 May 2026 10:30:00 GMT"
            for fmt in (
                "%a, %d %b %Y %H:%M:%S %Z",
                "%a, %d %b %Y %H:%M:%S %z",
                "%Y-%m-%dT%H:%M:%SZ",
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d"
            ):
                try:
                    dt = datetime.datetime.strptime(ts.strip(), fmt)
                    return dt.isoformat() + "Z"
                except ValueError:
                    continue
        except Exception:
            pass
            
    return str(ts)

def parse_raw_data(raw_records: List[Dict[str, Any]]) -> List[Document]:
    """
    Transforms list of raw data dictionaries into standardized Document objects.
    Applies text cleaning and normalization.
    """
    parsed_documents = []
    
    for raw in raw_records:
        source_url = raw.get("source_url", "")
        raw_content = raw.get("content", "")
        title = raw.get("title", "")
        author = raw.get("author", "anonymous")
        created_at_raw = raw.get("created_at")
        platform = raw.get("platform", "Unknown")
        
        # Clean title and content
        cleaned_title = clean_text(title)
        
        # If content contains HTML structure (e.g. from Web pages), parse using BeautifulSoup
        # parser fallback
        if "<" in raw_content and ">" in raw_content:
            try:
                soup = BeautifulSoup(raw_content, "html.parser")
                # Remove script and style elements
                for script in soup(["script", "style"]):
                    script.decompose()
                cleaned_content = soup.get_text(separator=" ")
            except Exception as e:
                logger.debug(f"BS4 parsing failed, falling back to regex text cleaner: {e}")
                cleaned_content = raw_content
        else:
            cleaned_content = raw_content
            
        cleaned_content = clean_text(cleaned_content)
        
        # Unescape HTML entities (e.g. &amp; -> &, &lt; -> <)
        cleaned_content = html.unescape(cleaned_content)
        cleaned_title = html.unescape(cleaned_title)
        
        # Build full content block (combining title and content for better context searches)
        full_text = cleaned_content
        if cleaned_title and cleaned_title.lower() not in cleaned_content.lower():
            full_text = f"{cleaned_title}. {cleaned_content}"
            
        iso_time = format_timestamp(created_at_raw)
        
        doc = Document(
            source_url=source_url,
            content=full_text,
            title=cleaned_title or None,
            author=author or None,
            created_at=iso_time,
            platform=platform
        )
        parsed_documents.append(doc)
        
    logger.info(f"Successfully parsed {len(parsed_documents)} raw data documents.")
    return parsed_documents
