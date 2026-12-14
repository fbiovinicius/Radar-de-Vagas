"""Exportador CSV incremental (linha a linha) para não perder dados em interrupções."""

import csv
from pathlib import Path

from vagas_radar.models.job import JobOpportunity

CSV_FIELDNAMES: tuple[str, ...] = (
    "fingerprint",
    "source",
    "title",
    "company",
    "location",
    "location_match",
    "level",
    "stipend",
    "url",
    "discovered_at",
)


class IncrementalCsvExporter:
    """Grava vagas linha a linha com flush imediato e deduplicação por fingerprint."""

    def __init__(self, csv_path: Path) -> None:
        self.csv_path = csv_path
        self._known_fingerprints = self._load_existing_fingerprints()

    def _load_existing_fingerprints(self) -> set[str]:
        if not self.csv_path.exists():
            return set()
        seen: set[str] = set()
        with self.csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                fp = (row.get("fingerprint") or "").strip()
                if fp:
                    seen.add(fp)
        return seen

    def append_jobs(self, jobs: list[JobOpportunity]) -> int:
        """Anexa novas vagas linha a linha, fazendo flush a cada registro."""
        if not jobs:
            return 0

        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        write_header = not self.csv_path.exists() or self.csv_path.stat().st_size == 0
        written = 0

        with self.csv_path.open("a", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDNAMES)
            if write_header:
                writer.writeheader()
                handle.flush()

            for job in jobs:
                fp = job.fingerprint
                if fp in self._known_fingerprints:
                    continue

                writer.writerow(
                    {
                        "fingerprint": fp,
                        "source": job.source,
                        "title": job.title,
                        "company": job.company,
                        "location": job.location,
                        "location_match": job.location_match.value,
                        "level": job.level.value,
                        "stipend": job.stipend or "",
                        "url": job.url,
                        "discovered_at": job.discovered_at.isoformat(),
                    }
                )
                handle.flush()
                self._known_fingerprints.add(fp)
                written += 1

        return written
