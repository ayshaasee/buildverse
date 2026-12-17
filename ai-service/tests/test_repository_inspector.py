def test_dependency_graph_includes_imported_enum():
    from app.repository_inspector import build_dependency_graph

    java_files = [
        {
            "file": "src/main/java/com/example/service/IncidentService.java",
            "package": "com.example.service",
            "name": "IncidentService",
            "type": "class",
            "spring_roles": ["Service"],
            "endpoints": [],
            "imports": ["com.example.enums.ServiceHealth"],
            "is_test": False,
            "constructor_dependencies": [],
            "field_dependencies": [],
            "setter_dependencies": [],
            "field_relationships": [],
        },
        {
            "file": "src/main/java/com/example/enums/ServiceHealth.java",
            "package": "com.example.enums",
            "name": "ServiceHealth",
            "type": "enum",
            "spring_roles": [],
            "endpoints": [],
            "imports": [],
            "is_test": False,
            "constructor_dependencies": [],
            "field_dependencies": [],
            "setter_dependencies": [],
            "field_relationships": [],
        },
    ]

    graph = build_dependency_graph(java_files)

    assert any(
        edge["source"] == "com.example.service.IncidentService"
        and edge["target"] == "com.example.enums.ServiceHealth"
        and "import" in edge["relationship_types"]
        for edge in graph["edges"]
    )
