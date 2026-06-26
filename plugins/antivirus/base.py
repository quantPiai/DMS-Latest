from abc import ABC, abstractmethod


class AntivirusPlugin(ABC):

    @abstractmethod
    def scan_file(self, file_path: str):
        pass

    @abstractmethod
    def scan_stream(self, stream):
        pass

    @abstractmethod
    def get_quarantine_list(self):
        pass