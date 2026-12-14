"""Interface base para canais de notificação."""

from abc import ABC, abstractmethod

from vagas_radar.models.job import JobOpportunity


class BaseNotifier(ABC):
    """Contrato padrão para envio de alertas de vagas."""

    @abstractmethod
    def send(self, jobs: list[JobOpportunity]) -> int:
        """Envia notificações para as vagas informadas e retorna a quantidade enviada."""
        raise NotImplementedError
