from plugins.antivirus.clamav_plugin import ClamAVPlugin

scanner = ClamAVPlugin()

result = scanner.scan_file("sample.pdf")

print(result)