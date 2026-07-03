from plugins.antivirus.clamav_plugin import ClamAVPlugin
from plugins.vector.ollama_vector_plugin import OllamaVectorPlugin
from plugins.vector.vertex_ai_plugin import VertexAIPlugin
from plugins.vector.pgvector_plugin import PgVectorPlugin
from plugins.vector.qdrant_plugin import QdrantPlugin

from config.settings import get_settings

settings = get_settings()


class PluginManager:

    def __init__(self):
        self.antivirus = ClamAVPlugin()
        self.vector_plugins = {
            "ollama": OllamaVectorPlugin(
                base_url=settings.OLLAMA_BASE_URL,
                model=settings.EMBEDDING_MODEL,
            ),

            "vertex": VertexAIPlugin(),

            #"qdrant": QdrantPlugin(),
        }

    def get_antivirus(self):
        return self.antivirus

    def register_vector(self, name, plugin):
        self.vector_plugins[name] = plugin

    def get_vector(self, name):
        return self.vector_plugins.get(name)
    

    def get_pgvector(self, db_session):
        return PgVectorPlugin(db_session)
    
    def close(self):
        for plugin in self.vector_plugins.values():
            if hasattr(plugin, "close"):
                plugin.close()