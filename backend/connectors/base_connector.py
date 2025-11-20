from abc import ABC, abstractmethod
from typing import Any


class Connector(ABC):
    def __init__(self, configurator: Any):
        self.configurator = configurator

    @abstractmethod
    def get_data(self):
        pass