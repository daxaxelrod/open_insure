import escrow
from django.test import SimpleTestCase, override_settings

from escrow import apps as escrow_apps
from escrow.agents.BitcoinAgent import BitcoinAgent
from escrow.agents.LoggingAgent import LoggingAgent


class EscrowConfigTests(SimpleTestCase):
    def _ready(self):
        escrow_apps.EscrowConfig("escrow", escrow).ready()
        return escrow_apps.agent

    @override_settings(ESCROW_AGENT="logger")
    def test_logging_agent_is_selected_and_usable(self):
        agent = self._ready()
        self.assertIsInstance(agent, LoggingAgent)
        agent.deposit("addr", 1)
        agent.withdraw("addr", 1)
        agent.get_balance_for_policy("addr")

    @override_settings(ESCROW_AGENT="bitcoin")
    def test_bitcoin_agent_is_selected(self):
        self.assertIsInstance(self._ready(), BitcoinAgent)

    @override_settings(ESCROW_AGENT="")
    def test_falls_back_to_logging_agent(self):
        self.assertIsInstance(self._ready(), LoggingAgent)
