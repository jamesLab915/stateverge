from driving_intelligence.geo.route_builder import videos_for_route_query


def search_routes(query: str, routes: list[dict], **kwargs):
    return videos_for_route_query(routes, query)
