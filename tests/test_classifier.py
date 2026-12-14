"""Testes unitários para o classificador de vagas."""

from vagas_radar.filters import JobClassifier
from vagas_radar.models import JobLevel, JobOpportunity, LocationMatch, WorkMode


def test_classifies_manaus_internship_and_notifies_immediately() -> None:
    classifier = JobClassifier(target_city="Manaus", target_state="AM")
    job = JobOpportunity(
        external_id="1",
        source="gupy",
        title="Estágio em Desenvolvimento Python",
        company="SIDIA",
        url="https://example.com/1",
        location="Manaus - AM",
        description="Bolsa auxílio de R$ 1.800,00. Atuação presencial no Distrito Industrial.",
    )

    result = classifier.classify(job)

    assert result.level == JobLevel.INTERNSHIP
    assert result.location_match == LocationMatch.MANAUS
    assert result.work_mode == WorkMode.ONSITE
    assert result.stipend == "R$ 1.800,00"
    assert classifier.should_notify_immediately(result) is True


def test_classifies_true_remote_internship_synonym() -> None:
    classifier = JobClassifier()
    job = JobOpportunity(
        external_id="2",
        source="github_issues",
        title="[Remoto] Software Engineering Intern na StartupX",
        company="StartupX",
        url="https://example.com/2",
        location="Remoto",
        description="Vaga 100% remoto para estudantes de todo o Brasil.",
    )

    result = classifier.classify(job)

    assert result.level == JobLevel.INTERNSHIP
    assert result.work_mode == WorkMode.REMOTE
    assert result.location_match == LocationMatch.REMOTE_BR
    assert classifier.should_notify_immediately(result) is True


def test_detects_fake_remote_with_state_restriction() -> None:
    classifier = JobClassifier()
    job = JobOpportunity(
        external_id="3",
        source="github_issues",
        title="[Remoto] Estágio Frontend",
        company="Empresa SP",
        url="https://example.com/3",
        location="Remoto",
        description="Trabalho remoto, porém é obrigatório residir em São Paulo.",
    )

    result = classifier.classify(job)

    assert result.level == JobLevel.INTERNSHIP
    assert result.location_match == LocationMatch.FAKE_REMOTE
    assert classifier.should_notify_immediately(result) is False


def test_junior_job_does_not_trigger_instant_internship_alert() -> None:
    classifier = JobClassifier()
    job = JobOpportunity(
        external_id="4",
        source="gupy",
        title="Desenvolvedor Python Júnior",
        company="Instituto Eldorado",
        url="https://example.com/4",
        location="Manaus - AM",
        description="Vaga CLT para desenvolvedor júnior em Manaus.",
    )

    result = classifier.classify(job)

    assert result.level == JobLevel.JUNIOR
    assert result.location_match == LocationMatch.MANAUS
    assert classifier.is_relevant_location(result) is True
    assert classifier.should_notify_immediately(result) is False


def test_excludes_jobs_from_other_cities_even_in_same_state() -> None:
    classifier = JobClassifier(target_city="Manaus", target_state="AM")
    campinas_job = JobOpportunity(
        external_id="5",
        source="gupy",
        title="Estágio em Software",
        company="Instituto Eldorado",
        url="https://example.com/5",
        location="Campinas - SP",
        description="Atuação presencial em Campinas.",
    )
    interior_am_job = JobOpportunity(
        external_id="6",
        source="iel",
        title="Estágio em TI",
        company="Empresa Interior",
        url="https://example.com/6",
        location="Itacoatiara - AM",
        description="Vaga presencial em Itacoatiara.",
    )

    assert classifier.is_relevant_location(classifier.classify(campinas_job)) is False
    assert classifier.is_relevant_location(classifier.classify(interior_am_job)) is False


def test_filters_only_tech_engineering_and_data_areas() -> None:
    classifier = JobClassifier(target_city="Manaus", target_state="AM")

    tech_intern = classifier.classify(
        JobOpportunity(
            external_id="7",
            source="gupy",
            title="Estágio em Android Embarcado - Kernel",
            company="Instituto Eldorado",
            url="https://example.com/7",
            location="Manaus - AM",
        )
    )
    data_intern = classifier.classify(
        JobOpportunity(
            external_id="8",
            source="iel",
            title="Estágio em Ciência de Dados e BI",
            company="Empresa Manaus",
            url="https://example.com/8",
            location="Manaus - AM",
        )
    )
    non_tech_intern = classifier.classify(
        JobOpportunity(
            external_id="9",
            source="iel",
            title="Estágio em Contabilidade",
            company="Escritório Contábil",
            url="https://example.com/9",
            location="Manaus - AM",
        )
    )
    safety_intern = classifier.classify(
        JobOpportunity(
            external_id="10",
            source="gupy",
            title="Estagiário(a) Técnico em Segurança do Trabalho",
            company="Bemol",
            url="https://example.com/10",
            location="Manaus - AM",
        )
    )

    assert classifier.should_notify_immediately(tech_intern) is True
    assert classifier.should_notify_immediately(data_intern) is True
    assert classifier.is_relevant_job(non_tech_intern) is False
    assert classifier.should_notify_immediately(non_tech_intern) is False
    assert classifier.is_relevant_job(safety_intern) is False
    assert classifier.should_notify_immediately(safety_intern) is False


def test_excludes_generic_engineering_but_captures_computing_courses_in_description() -> None:
    classifier = JobClassifier(target_city="Manaus", target_state="AM")

    process_eng = classifier.classify(
        JobOpportunity(
            external_id="11",
            source="ciee",
            title="Estágio em Engenharia de Processos - Manaus",
            company="Flextronics",
            url="https://example.com/11",
            location="Manaus - AM",
            description="Atuação na linha de produção industrial.",
        )
    )
    facilities_eng = classifier.classify(
        JobOpportunity(
            external_id="12",
            source="ciee",
            title="Estágio Engenharia Facilities - Manaus",
            company="Flextronics",
            url="https://example.com/12",
            location="Manaus - AM",
            description="Manutenção predial e utilidades.",
        )
    )
    course_in_desc = classifier.classify(
        JobOpportunity(
            external_id="13",
            source="ciee",
            title="Programa de Estágio 2027 - Manaus",
            company="Instituto Local",
            url="https://example.com/13",
            location="Manaus - AM",
            description=(
                "Requisitos: cursando Ciência da Computação, Engenharia da Computação "
                "ou Engenharia de Software a partir do 4º período."
            ),
        )
    )

    assert classifier.is_relevant_job(process_eng) is False
    assert classifier.is_relevant_job(facilities_eng) is False
    assert classifier.is_relevant_job(course_in_desc) is True
    assert classifier.should_notify_immediately(course_in_desc) is True


def test_allows_general_internship_programs_in_manaus_but_blocks_aprendiz() -> None:
    classifier = JobClassifier(target_city="Manaus", target_state="AM")

    manaus_program = classifier.classify(
        JobOpportunity(
            external_id="14",
            source="ciee",
            title="3M — Programa de Estágio 3M 2027",
            company="3M",
            url="https://solucoes.ciee.org.br/vitrine/14/detalhe",
            location="Manaus - AM, Itapetininga - SP",
        )
    )
    aprendiz_manaus = classifier.classify(
        JobOpportunity(
            external_id="15",
            source="ciee",
            title="Mercado Livre — Programa de Aprendiz",
            company="Mercado Livre",
            url="https://solucoes.ciee.org.br/vitrine/15/detalhe",
            location="Manaus - AM",
        )
    )

    assert classifier.is_relevant_job(manaus_program) is True
    assert classifier.should_notify_immediately(manaus_program) is True
    assert classifier.is_relevant_job(aprendiz_manaus) is False


def test_rejects_other_state_onsite_even_if_description_mentions_remote() -> None:
    classifier = JobClassifier(target_city="Manaus", target_state="AM")

    sp_job = classifier.classify(
        JobOpportunity(
            external_id="16",
            source="greenhouse",
            title="Software Engineering Intern",
            company="Brex",
            url="https://example.com/16",
            location="São Paulo, São Paulo, Brazil",
            description="You will collaborate with remote teams across the US and Brazil.",
        )
    )
    indaiatuba_job = classifier.classify(
        JobOpportunity(
            external_id="17",
            source="linkedin",
            title="Estagiário de TI - Indaiatuba/SP",
            company="ATIBRA",
            url="https://www.linkedin.com/jobs/view/17/",
            location="Indaiatuba, SP",
        )
    )

    assert sp_job.location_match == LocationMatch.OTHER
    assert classifier.is_relevant_job(sp_job) is False
    assert indaiatuba_job.location_match == LocationMatch.OTHER
    assert classifier.is_relevant_job(indaiatuba_job) is False
