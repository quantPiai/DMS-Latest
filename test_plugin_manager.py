from plugins.plugin_manager.manager import PluginManager
from config.database import SessionLocal

pm = PluginManager()

db = SessionLocal()

print(pm.get_antivirus())
print(pm.get_vector("ollama"))
print(pm.get_vector("vertex"))
print(pm.get_vector("qdrant"))
print(pm.get_pgvector(db))