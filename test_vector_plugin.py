from plugins.plugin_manager.manager import PluginManager
from plugins.vector.ollama_vector_plugin import OllamaVectorPlugin

manager = PluginManager()

vector_plugin = OllamaVectorPlugin(
    base_url="http://localhost:11434",
    model="nomic-embed-text"
)

manager.register_vector(
    "ollama",
    vector_plugin
)

plugin = manager.get_vector("ollama")

embedding = plugin.generate_embedding(
    "Invoice from ABC Technologies"
)

print("Embedding Length:", len(embedding))
print("First 5 values:", embedding[:5])