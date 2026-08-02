from services.extractors.cloud_links import direct_link_candidates
from services.extractors.protected import protected_platform_message
from services.extractors.selfstudys import extract_selfstudys_candidates


HTML_EXTRACTORS = (
    extract_selfstudys_candidates,
)

__all__ = [
    "HTML_EXTRACTORS",
    "direct_link_candidates",
    "protected_platform_message",
]
