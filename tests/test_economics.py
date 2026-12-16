import pytest

from windaep.economics import TFM_ENERGY_MWH, TFM_IRR, TFM_SENSITIVITY_IRR, Economics

eco = Economics()


def test_reproduces_tfm_first_year_operating_margin():
    # Tabla 7 del TFM, año 2023: margen de explotación 1.895.226,10 €.
    assert eco.cash_flows(TFM_ENERGY_MWH)[0] == pytest.approx(1_895_226.10, abs=0.01)


def test_reproduces_tfm_irr():
    assert eco.irr(eco.cash_flows(TFM_ENERGY_MWH)) == pytest.approx(TFM_IRR, abs=5e-5)


@pytest.mark.parametrize("price,irr", TFM_SENSITIVITY_IRR.items())
def test_reproduces_tfm_sensitivity_table(price, irr):
    assert eco.irr(eco.cash_flows(TFM_ENERGY_MWH, price)) == pytest.approx(irr, abs=5e-5)


def test_tfm_npv_matches_excel_npv_with_investment_inside():
    """El VAN del TFM a 54 €/MWh (8.586.156,61 €) es el VAN correcto dividido por 1,08."""
    correct = eco.npv(eco.cash_flows(TFM_ENERGY_MWH, 54))
    assert correct / 1.08 == pytest.approx(8_586_156.61, abs=1.0)


def test_break_even_price_gives_zero_npv_and_discount_rate_irr():
    p = eco.break_even_price(TFM_ENERGY_MWH)
    flows = eco.cash_flows(TFM_ENERGY_MWH, p)
    assert eco.npv(flows) == pytest.approx(0, abs=1)
    assert eco.irr(flows) == pytest.approx(eco.discount_rate, abs=1e-6)
    assert 43 < p < 44  # el TFM concluye "viable a partir de 44 €/MWh"
