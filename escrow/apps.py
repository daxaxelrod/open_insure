import logging

from django.apps import AppConfig
from django.conf import settings

logger = logging.getLogger(__name__)

# Set by EscrowConfig.ready(). Note: this app is not in INSTALLED_APPS yet, so
# nothing currently initialises or uses it.
agent = None


class EscrowConfig(AppConfig):
    name = "escrow"

    def ready(self):
        from escrow.agents.BitcoinAgent import BitcoinAgent
        from escrow.agents.LoggingAgent import LoggingAgent
        from escrow.agents.StripeAgent import StripeAgent

        global agent
        # Initialize main escrow agent
        escrow_agent = getattr(settings, "ESCROW_AGENT", None)
        if escrow_agent == "logger":
            agent = LoggingAgent()
        elif escrow_agent == "stripe":
            agent = StripeAgent()
        elif escrow_agent == "bitcoin":
            agent = BitcoinAgent()
        else:
            logger.info("ESCROW_AGENT not set in .env")
            agent = LoggingAgent()
