"""Coletores (adapters) de vagas."""

from vagas_radar.scrapers.base import BaseScraper
from vagas_radar.scrapers.ciee import CieeScraper
from vagas_radar.scrapers.github_issues import GitHubIssuesScraper
from vagas_radar.scrapers.greenhouse import GreenhouseScraper
from vagas_radar.scrapers.gupy import GupyScraper
from vagas_radar.scrapers.iel import IelScraper
from vagas_radar.scrapers.linkedin import LinkedInPublicScraper
from vagas_radar.scrapers.manaus_local import ManausLocalScraper
from vagas_radar.scrapers.programathor import ProgramathorScraper

__all__ = [
    "BaseScraper",
    "CieeScraper",
    "GitHubIssuesScraper",
    "GreenhouseScraper",
    "GupyScraper",
    "IelScraper",
    "LinkedInPublicScraper",
    "ManausLocalScraper",
    "ProgramathorScraper",
]
