"""Classificação de nível, modalidade geográfica e elegibilidade para alerta."""

import re
import unicodedata

from vagas_radar.models.job import JobLevel, JobOpportunity, LocationMatch, WorkMode

INTERNSHIP_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bestagi[oa](?:ri[oa])?\b"),
    re.compile(r"\bprograma de estagio\b"),
    re.compile(r"\bintern(?:ship)?\b"),
    re.compile(r"\bbolsista\b"),
    re.compile(r"\biniciacao tecnologica\b"),
    re.compile(r"\bjovem talento\b"),
)

TRAINEE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\btrainee\b"),
)

JUNIOR_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bjunior\b"),
    re.compile(r"\bjr\.?\b"),
    re.compile(r"\bentry[\s-]?level\b"),
)

REMOTE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b100%\s*remoto\b"),
    re.compile(r"\bremoto\b"),
    re.compile(r"\bremote\b"),
    re.compile(r"\bhome\s*office\b"),
    re.compile(r"\banywhere\b"),
    re.compile(r"\btrabalho remoto\b"),
)

HYBRID_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bhibrid[oa]\b"),
    re.compile(r"\bhybrid\b"),
)

ONSITE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bpresencial\b"),
    re.compile(r"\bon[\s-]?site\b"),
)

OTHER_BRAZIL_STATES_OR_CITIES: tuple[str, ...] = (
    "sao paulo",
    "rio de janeiro",
    "belo horizonte",
    "curitiba",
    "porto alegre",
    "florianopolis",
    "recife",
    "campinas",
    "brasilia",
    "fortaleza",
    "salvador",
    "sp",
    "rj",
    "mg",
    "pr",
    "rs",
    "sc",
    "pe",
    "df",
    "ce",
    "ba",
)

OTHER_BRAZIL_STATE_CODES: tuple[str, ...] = (
    "ac",
    "al",
    "ap",
    "ba",
    "ce",
    "df",
    "es",
    "go",
    "ma",
    "mg",
    "ms",
    "mt",
    "pa",
    "pb",
    "pe",
    "pi",
    "pr",
    "rj",
    "rn",
    "ro",
    "rr",
    "rs",
    "sc",
    "se",
    "sp",
    "to",
)

OTHER_CITY_OR_STATE_IN_LOCATION_RE = re.compile(
    r"(?:"
    + r"\b(?:"
    + "|".join(OTHER_BRAZIL_STATES_OR_CITIES)
    + r")\b"
    + r"|(?:,|-|/|\()\s*(?:"
    + "|".join(OTHER_BRAZIL_STATE_CODES)
    + r")\b)"
)

FAKE_REMOTE_RESTRICTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:residir|morar|disponibilidade|presencial|hibrid[oa])\s+(?:em|na|no|para)\s+"
        r"(?:" + "|".join(OTHER_BRAZIL_STATES_OR_CITIES) + r")\b"
    ),
    re.compile(
        r"\bsomente\s+(?:para\s+)?(?:" + "|".join(OTHER_BRAZIL_STATES_OR_CITIES) + r")\b"
    ),
)

STIPEND_PATTERN = re.compile(
    r"(?:r\$\s*\d{1,2}\.?\d{3}(?:,\d{2})?(?:\s*(?:a|-|ate)\s*r?\$?\s*\d{1,2}\.?\d{3}(?:,\d{2})?)?)",
    re.IGNORECASE,
)

INHERENTLY_TECH_SOURCES: frozenset[str] = frozenset({"github_issues", "programathor"})

TECH_RELATED_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\btecnologia\b"),
    re.compile(r"\bt\.?i\.?\b"),
    re.compile(r"\bsoftware\b"),
    re.compile(r"\bdesenvolv\w*"),
    re.compile(r"\bdev(?:eloper|ops)?\b"),
    re.compile(r"\bprogramad\w*"),
    re.compile(r"\b(?:back|front|full)[\s-]?end\b"),
    re.compile(r"\bfull[\s-]?stack\b"),
    re.compile(r"\b(?:mobile|android|ios|web)\b"),
    re.compile(
        r"\b(?:python|java|kotlin|javascript|typescript|react|angular|vue|node\.?js|golang|rust|php|ruby|sql|nosql)\b"
    ),
    re.compile(r"(?:c\+\+|c#|\.net)\b"),
    re.compile(r"\b(?:dados|data|analytics|business intelligence|power\s*bi|bi)\b"),
    re.compile(r"\b(?:inteligencia artificial|machine learning|deep learning|ia|ai|ml)\b"),
    re.compile(r"\b(?:cloud|aws|azure|gcp|sre|infraestrutura|redes)\b"),
    re.compile(r"\b(?:ciberseguranca|cybersecurity|seguranca da informacao|infosec)\b"),
    re.compile(
        r"\b(?:qa|quality assurance|qualidade de software|automacao de testes|testes de software|analista de testes|tester)\b"
    ),
    re.compile(r"\b(?:embarcad[oa]s?|embedded|firmware|kernel|hardware|iot|telecom|rtl)\b"),
    re.compile(r"\b(?:sistemas|computacao|informatica|suporte tecnico|help\s*desk)\b"),
    re.compile(
        r"\b(?:engenharia d[ae] computacao|ciencias? da computacao|engenharia de software)\b"
    ),
    re.compile(
        r"\b(?:engenharia de dados|engenharia de ia|engenharia de machine learning|engenharia de sistemas)\b"
    ),
    re.compile(
        r"\b(?:software|data|ml|ai|machine learning|devops|cloud|qa|platform|backend|frontend|fullstack|mobile|embedded|site reliability)\s+engineer\b"
    ),
    re.compile(r"\b(?:ux|ui|product designer|produto digital)\b"),
)

NON_TECH_EXCLUSION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bseguranca do trabalho\b"),
    re.compile(r"\b(?:contabilidade|pedagogia|administracao|direito|enfermagem)\b"),
    re.compile(r"\b(?:farmacia|nutricao|psicologia|fisioterapia|odontologia|medicina)\b"),
    re.compile(r"\b(?:recursos humanos|departamento pessoal|publicidade|jornalismo)\b"),
    re.compile(r"\b(?:financeiro|fiscal|comercial|vendas|recepcao|manufatura|almoxarifado)\b"),
    re.compile(r"\bservicos? administrativos?\b"),
    re.compile(r"\b(?:jovem aprendiz|aprendizagem|aprendiz)\b"),
)

GENERAL_INTERNSHIP_PROGRAM_PATTERN = re.compile(r"\bprograma de estagio\b")


def normalize_text(text: str) -> str:
    """Remove acentos, converte para minúsculas e normaliza espaços."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", ascii_text.lower()).strip()


class JobClassifier:
    """Classifica vagas por nível (estágio, júnior, etc.) e aderência geográfica."""

    def __init__(self, target_city: str = "Manaus", target_state: str = "AM") -> None:
        self.target_city = normalize_text(target_city)
        self.target_state = normalize_text(target_state)

    def classify(self, job: JobOpportunity) -> JobOpportunity:
        """Enriquece a vaga com nível, modalidade, localização e bolsa-auxílio."""
        tags_text = " ".join(job.tags)
        combined_text = f"{job.title}\n{tags_text}\n{job.location}\n{job.description}"

        level = self.detect_level(f"{job.title}\n{tags_text}\n{job.description}")
        work_mode = self.detect_work_mode(combined_text)
        location_match = self.detect_location_match(
            location=f"{job.location} {tags_text}",
            description=f"{job.title}\n{job.description}",
            work_mode=work_mode,
        )
        stipend = job.stipend or self.extract_stipend(job.description)

        return job.model_copy(
            update={
                "level": level,
                "work_mode": work_mode,
                "location_match": location_match,
                "stipend": stipend,
            }
        )

    def detect_level(self, text: str) -> JobLevel:
        """Identifica o nível da vaga (estágio, trainee, júnior ou outro)."""
        norm = normalize_text(text)
        if any(pattern.search(norm) for pattern in INTERNSHIP_PATTERNS):
            return JobLevel.INTERNSHIP
        if any(pattern.search(norm) for pattern in TRAINEE_PATTERNS):
            return JobLevel.TRAINEE
        if any(pattern.search(norm) for pattern in JUNIOR_PATTERNS):
            return JobLevel.JUNIOR
        return JobLevel.OTHER

    def detect_work_mode(self, text: str) -> WorkMode:
        """Identifica a modalidade de trabalho (remoto, híbrido, presencial)."""
        norm = normalize_text(text)
        if any(pattern.search(norm) for pattern in HYBRID_PATTERNS):
            return WorkMode.HYBRID
        if any(pattern.search(norm) for pattern in REMOTE_PATTERNS):
            return WorkMode.REMOTE
        if any(pattern.search(norm) for pattern in ONSITE_PATTERNS):
            return WorkMode.ONSITE
        return WorkMode.UNKNOWN

    def detect_location_match(
        self,
        location: str,
        description: str,
        work_mode: WorkMode | None = None,
    ) -> LocationMatch:
        """Classifica se a vaga é de Manaus, 100% Remota ou Falso Remoto."""
        norm_loc = normalize_text(location)
        norm_desc = normalize_text(description)
        full_text = f"{norm_loc} {norm_desc}"

        if self._mentions_target_city(full_text):
            return LocationMatch.MANAUS

        loc_has_remote = any(pattern.search(norm_loc) for pattern in REMOTE_PATTERNS)
        loc_has_other_br_place = bool(OTHER_CITY_OR_STATE_IN_LOCATION_RE.search(norm_loc))

        # Se o campo de localização aponta outra cidade/estado do Brasil sem dizer "Remoto",
        # não é vaga 100% remota (mesmo que o texto da descrição mencione "remote team", etc.)
        if loc_has_other_br_place and not loc_has_remote:
            return LocationMatch.OTHER

        resolved_mode = work_mode or self.detect_work_mode(full_text)
        has_remote_signal = loc_has_remote or (
            not norm_loc
            and (
                resolved_mode == WorkMode.REMOTE
                or any(pattern.search(norm_desc) for pattern in REMOTE_PATTERNS)
            )
        )

        if has_remote_signal:
            if any(pattern.search(full_text) for pattern in FAKE_REMOTE_RESTRICTION_PATTERNS):
                return LocationMatch.FAKE_REMOTE
            if resolved_mode == WorkMode.HYBRID:
                return LocationMatch.FAKE_REMOTE
            return LocationMatch.REMOTE_BR

        return LocationMatch.OTHER

    def extract_stipend(self, description: str) -> str | None:
        """Extrai menção simples de bolsa-auxílio/salário em reais, se houver."""
        if not description:
            return None
        match = STIPEND_PATTERN.search(description)
        return match.group(0).strip() if match else None

    def is_relevant_location(self, job: JobOpportunity) -> bool:
        """Retorna True apenas para vagas explicitamente de Manaus ou 100% Remotas."""
        return job.location_match in {
            LocationMatch.MANAUS,
            LocationMatch.REMOTE_BR,
        }

    def is_tech_or_related(self, job: JobOpportunity) -> bool:
        """Retorna True para vagas de tecnologia e áreas correlatas (engenharia, dados)."""
        if job.source.strip().lower() in INHERENTLY_TECH_SOURCES:
            return True

        searchable = normalize_text(f"{job.title} {' '.join(job.tags)} {job.description}")
        has_tech_signal = any(pattern.search(searchable) for pattern in TECH_RELATED_PATTERNS)
        if has_tech_signal:
            return True

        if any(pattern.search(searchable) for pattern in NON_TECH_EXCLUSION_PATTERNS):
            return False

        # Permite "Programa de Estágio" geral em Manaus (costuma contemplar cursos de TI/Computação)
        return bool(
            job.location_match == LocationMatch.MANAUS
            and GENERAL_INTERNSHIP_PROGRAM_PATTERN.search(searchable)
        )

    def is_relevant_job(self, job: JobOpportunity) -> bool:
        """Retorna True apenas para estágios de Manaus/Remoto em tecnologia, dados ou computação."""
        return (
            job.level == JobLevel.INTERNSHIP
            and self.is_relevant_location(job)
            and self.is_tech_or_related(job)
        )

    def should_notify_immediately(self, job: JobOpportunity) -> bool:
        """Retorna True para estágios tech/dados/computação em Manaus ou 100% Remoto."""
        return self.is_relevant_job(job)

    def _mentions_target_city(self, normalized_text: str) -> bool:
        """Verifica se o texto especifica explicitamente a cidade alvo (ex.: Manaus)."""
        return bool(re.search(rf"\b{re.escape(self.target_city)}\b", normalized_text))
