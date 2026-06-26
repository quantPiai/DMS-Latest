from plugins.plugin_manager.manager import PluginManager

pm = PluginManager()

result = pm.get_antivirus().scan_file("invoice.pdf")

print(result)