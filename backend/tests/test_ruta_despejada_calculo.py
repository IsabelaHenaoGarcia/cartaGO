import networkx as nx

from app.services.ruta_despejada import costo_arista, dos_rutas, peso_penalizacion


def grafo_ruta():
    graph = nx.Graph()
    graph.add_edge("O", "A", longitud=1)
    graph.add_edge("A", "D", longitud=1)
    graph.add_edge("O", "B", longitud=1.2)
    graph.add_edge("B", "D", longitud=1.2)
    return graph


def test_bache_penaliza_tambien_a_pie_y_menos_que_moto():
    assert peso_penalizacion("alto", "bache", "peaton") > 0
    assert peso_penalizacion("alto", "bache", "moto") > peso_penalizacion("alto", "bache", "peaton")


def test_costo_arista_suma_penalizacion_y_factores_temporales():
    assert costo_arista(10, [{"nivel": "critico", "categoria": "bache"}], calor_norm=0) > 10
    assert costo_arista(10, [], calor_norm=1) > 10
    assert costo_arista(10, [], es_noche=True, oscuridad=1) > 10


def test_dos_rutas_elige_menos_problemas():
    graph = grafo_ruta()
    result = dos_rutas(graph, "O", "D", {("O", "A"): [8], ("A", "D"): [8]}, tope_desvio=0.5)
    assert result["despejada"]["nodos"] == ["O", "B", "D"]
    assert result["misma"] is False


def test_dos_rutas_respeta_tope_y_reusa_rapida_si_no_mejora():
    graph = grafo_ruta()
    result = dos_rutas(graph, "O", "D", {("O", "A"): [100], ("A", "D"): [100]}, tope_desvio=0.1)
    assert result["despejada"]["metros"] <= result["rapida"]["metros"] * 1.1
    assert result["misma"] is True


def test_reporte_resuelto_no_desvia():
    graph = grafo_ruta()
    result = dos_rutas(graph, "O", "D", {("O", "A"): [{"nivel": "critico", "categoria": "bache", "estado": "resuelto"}]})
    assert result["misma"] is True
