import subprocess
from plugins.antivirus.base import AntivirusPlugin


class ClamAVPlugin(AntivirusPlugin):

    def scan_file(self, file_path: str):
        print("=== CLAMAV SCAN START ===")
        print("Scanning:", file_path)

        result = subprocess.run(
            [r"C:\Program Files\ClamAV\clamscan.exe", file_path],
            capture_output=True,
            text=True
        )
        print("Return code:", result.returncode)
        print(result.stdout)
        print(result.stderr)
        infected = "FOUND" in result.stdout

        threat = None
        if infected:
            for line in result.stdout.splitlines():
                if "FOUND" in line:
                    threat = line.split(":")[-1].replace("FOUND", "").strip()
                    break

        return {
            "safe": not infected,
            "threat": threat
        }

    def scan_stream(self, stream):
        return {
            "safe": True,
            "threat": None
        }

    def get_quarantine_list(self):
        return []