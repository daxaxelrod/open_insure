import logging
from escrow.agents.Base import Agent


logger = logging.getLogger(__name__)

class LoggingAgent(Agent):

    def __init__(self, name=None, balance=0):
        super().__init__(name, balance)
        logger.error(f"USING SIMPLE LOGGING ESCROW AGENT, not meant for production use")
        self.log = []

    def deposit(self, address, amount):
        logger.info(f"Depositing {amount} to {address}")

    def withdraw(self, address, amount):
        logger.info(f"Withdrawing {amount} from {address}")

    def get_balance_for_policy(self, address):
        logger.info(f"Getting balance for policy {address}")
