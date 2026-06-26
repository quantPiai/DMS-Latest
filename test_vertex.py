from plugins.plugin_manager.manager import PluginManager

manager = PluginManager()

plugin = manager.get_vector("vertex")

plugin.store_embedding(
    1,
    [0.1, 0.2, 0.3]
)

results = plugin.search_similar(
    [0.1, 0.2, 0.3]
)

print(results)

manager.close()