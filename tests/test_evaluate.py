import pandas as pd
import pytest

from src.evaluate import comparar, metricas, relatorio_md


def series(*valores: bool) -> pd.Series:
    return pd.Series(list(valores), dtype=bool)


def test_metricas_em_caso_pequeno_conferido_a_mao():
    """5 leads. Gabarito: sim, sim, não, não, sim. Classificador: sim, não, não, sim, sim.

    vp = 2 (leads 1 e 5), fn = 1 (lead 2), fp = 1 (lead 4), vn = 1 (lead 3).
    acurácia = 3/5, precisão = 2/3, recall = 2/3.
    """
    m = metricas(series(True, True, False, False, True), series(True, False, False, True, True))

    assert (m["vp"], m["fn"], m["fp"], m["vn"]) == (2, 1, 1, 1)
    assert m["acuracia"] == pytest.approx(3 / 5)
    assert m["precisao"] == pytest.approx(2 / 3)
    assert m["recall"] == pytest.approx(2 / 3)


def test_metricas_com_tudo_certo_da_100_por_cento():
    m = metricas(series(True, False, True), series(True, False, True))

    assert m["acuracia"] == m["precisao"] == m["recall"] == 1.0


def test_metricas_sem_nenhum_sim_do_classificador_nao_tem_precisao():
    """Sem nenhum 'sim', a precisão seria 0/0. O resultado é None, e não um número inventado."""
    m = metricas(series(True, False), series(False, False))

    assert m["precisao"] is None
    assert m["recall"] == 0.0
    assert m["acuracia"] == 0.5


def test_metricas_sem_bom_lead_no_gabarito_nao_tem_recall():
    m = metricas(series(False, False), series(True, False))

    assert m["recall"] is None
    assert m["precisao"] == 0.0


@pytest.fixture
def vereditos() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "lead_id": ["L01", "L02"],
            "empresa": ["Empresa A", "Empresa B"],
            "categoria": ["Padaria", "Academia"],
            "bom_lead": [True, True],
            "prioridade": [1, 2],
            "motivo": ["Motivo do classificador A", "Motivo do classificador B"],
        }
    )


@pytest.fixture
def gabarito() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "lead_id": ["L02", "L01"],  # ordem diferente dos vereditos, de propósito
            "bom_lead": [False, True],
            "prioridade": ["baixa", "alta"],
            "motivo": ["Texto do operador B", "Texto do operador A"],
        }
    )


def test_comparar_junta_pelo_lead_id_e_nao_pela_ordem(vereditos, gabarito):
    junto = comparar(vereditos, gabarito).set_index("lead_id")

    assert bool(junto.loc["L01", "acertou"]) is True
    assert bool(junto.loc["L02", "acertou"]) is False


def test_comparar_com_lead_do_gabarito_sem_veredito_levanta_erro(vereditos, gabarito):
    with pytest.raises(ValueError, match="L02"):
        comparar(vereditos[vereditos["lead_id"] == "L01"], gabarito)


def test_relatorio_md_mostra_metricas_e_erros_sem_o_texto_do_operador(vereditos, gabarito):
    texto = relatorio_md("Título", {"Baseline": comparar(vereditos, gabarito)})

    assert "| Baseline | 50% | 50% | 100% | 1 de 2 |" in texto
    assert "Empresa B" in texto and "Motivo do classificador B" in texto
    assert "Texto do operador" not in texto
