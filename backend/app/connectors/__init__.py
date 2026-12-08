"""Connector plugin package for Job Radar.

Importing this package registers all 7 Tier-1 website connectors, the local PDF
watch-folder connector, and the config-driven generic website connector.
"""

from app.connectors.base import BaseConnector
from app.connectors.registry import (
    CONNECTOR_REGISTRY,
    get_connector,
    list_connectors,
    register_connector,
)
from app.connectors.urls import DomainNotAllowedError, is_host_exact_allowed, is_official_domain
from app.utils.dates import parse_date_flexible
from app.connectors.cu_chayan import CUChayanConnector
from app.connectors.employment_news import EmploymentNewsConnector
from app.connectors.facultytick import FacultyTickConnector
from app.connectors.freejobalert import FreeJobAlertConnector
from app.connectors.generic_config import GenericConfigConnector, test_preview
from app.connectors.indgovtjobs import IndGovtJobsConnector
from app.connectors.pdf_watch import (
    PDFWatchConnector,
    extract_printed_official_urls,
    parse_edition_date_range,
    split_employment_news_text,
)
from app.connectors.sarkariresult import SarkariResultConnector
from app.connectors.scifellow import SciFellowConnector

__all__ = [
    "BaseConnector",
    "CONNECTOR_REGISTRY",
    "DomainNotAllowedError",
    "get_connector",
    "is_host_exact_allowed",
    "is_official_domain",
    "list_connectors",
    "parse_date_flexible",
    "register_connector",
    "EmploymentNewsConnector",
    "CUChayanConnector",
    "FreeJobAlertConnector",
    "SarkariResultConnector",
    "IndGovtJobsConnector",
    "FacultyTickConnector",
    "SciFellowConnector",
    "PDFWatchConnector",
    "GenericConfigConnector",
    "test_preview",
    "parse_edition_date_range",
    "split_employment_news_text",
    "extract_printed_official_urls",
]
