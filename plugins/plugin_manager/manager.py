from plugins.antivirus.clamav_plugin import ClamAVPlugin
from plugins.vector.qdrant_plugin import QdrantPlugin
from plugins.vector.vertex_ai_plugin import VertexAIPlugin


class PluginManager:

    def __init__(self):
        self.antivirus = ClamAVPlugin()
        self.vector_plugins = {
            "vertex": VertexAIPlugin()
        }

    def get_antivirus(self):
        return self.antivirus

    def register_vector(self, name, plugin):
        self.vector_plugins[name] = plugin

    def get_vector(self, name):
        return self.vector_plugins.get(name)
    
    def close(self):
        for plugin in self.vector_plugins.values():
            if hasattr(plugin, "close"):
                plugin.close()