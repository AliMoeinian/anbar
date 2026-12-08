"""Independent enumeration and exhaustive-search checks of the calculation engine."""
from fractions import Fraction as F
from itertools import product
import random
import unittest

from inventory import InputError, distribution, lead_time_demand, mean, quantile, solve


def rows(values, probabilities):
    return [{"value": str(x), "probability": str(p)} for x, p in zip(values, probabilities)]


def enumeration(demand, lead):
    # Independent oracle: enumerate ordered demand sequences, not convolution.
    pmf = {}
    for length, weight in lead.items():
        for sequence in product(demand, repeat=int(length)):
            probability = weight
            for x in sequence:
                probability *= demand[x]
            total = sum(sequence, F(0))
            pmf[total] = pmf.get(total, F(0)) + probability
    return pmf


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.first = {"model": "1", "demand": rows([1, 2, 3, 4], [20, 40, 30, 10]),
                      "lead_time": "2", "service_level": "94"}
        self.second = {"model": "2", "demand": rows([0, 1, 2, 3], [20, 40, 30, 10]),
                       "lead": rows([1, 2, 3], [20, 50, 30]), "service_level": "90"}
        self.third = {"model": "3", "demand": rows([60,65,70,75,80,85,90], [6,12,19,26,20,10,7]),
                      "annual_demand": "10000", "order_quantity": "2000",
                      "shortage_cost": "5000", "holding_cost": "1000"}

    def test_pdf_first_corrected(self):
        answer = solve(self.first)
        self.assertEqual((answer["mean"], answer["reorder_point"], answer["safety_stock"]), (4.6, 7, 2.4))
        self.assertEqual(answer["service_level"], 99)
        self.assertEqual([r["probability"] for r in answer["distribution"]], [4,16,28,28,17,6,1])

    def test_pdf_second_corrected(self):
        answer = solve(self.second)
        self.assertEqual((answer["mean"], answer["reorder_point"], answer["safety_stock"]), (2.73, 5, 2.27))
        self.assertEqual(answer["service_level"], 94.88)

    def test_pdf_third_costs(self):
        answer = solve(self.third)
        self.assertEqual((answer["mean"], answer["reorder_point"], answer["safety_stock"]), (75,90,15))
        self.assertEqual(answer["total_cost"], 15000)
        self.assertEqual([r["r"] for r in answer["scenarios"]], [75,80,85,90])
        self.assertEqual([r["total"] for r in answer["scenarios"]], [76250,35000,18750,15000])

    def test_random_convolutions_against_enumeration(self):
        rng = random.Random(851)
        for _ in range(65):
            values = sorted(rng.sample(range(9), 3))
            a, b = sorted(rng.sample(range(1, 100), 2))
            demand = distribution(rows(values, [a,b-a,100-b]), "demand")
            lead = {F(0):F(1,10), F(1):F(2,10), F(3):F(7,10)}
            actual = lead_time_demand(demand, lead)
            self.assertEqual(actual, enumeration(demand, lead))
            self.assertEqual(sum(actual.values()), 1)
            self.assertEqual(mean(actual), mean(demand) * mean(lead))

    def test_random_cost_optima_against_every_integer(self):
        rng = random.Random(372)
        for _ in range(100):
            values = sorted(rng.sample(range(21), 4))
            cuts = sorted(rng.sample(range(1,100), 3))
            probabilities = [cuts[0], cuts[1]-cuts[0], cuts[2]-cuts[1], 100-cuts[2]]
            pmf = {F(x):F(p,100) for x,p in zip(values,probabilities)}
            annual, quantity, c, h = rng.randint(1,100), rng.randint(1,20), rng.randint(0,30), rng.randint(0,30)
            data = {"model":"3", "demand":rows(values,probabilities), "annual_demand":str(annual),
                    "order_quantity":str(quantity),"shortage_cost":str(c),"holding_cost":str(h)}
            answer = solve(data)
            average = mean(pmf)
            start = -(-average.numerator//average.denominator)
            def objective(r):
                return h*(r-average) + F(c*annual,quantity)*sum((max(x-r,0)*p for x,p in pmf.items()),F(0))
            # Also check points above max demand to cover zero holding cost.
            brute = min(range(start,max(values)+4),key=lambda r:(objective(r),r))
            self.assertEqual(answer["reorder_point"], brute)
            self.assertAlmostEqual(answer["total_cost"], float(objective(brute)), places=9)

    def test_exact_cumulative_boundary(self):
        self.first["service_level"] = "93"
        self.assertEqual(solve(self.first)["reorder_point"], 6)
        self.first["service_level"] = "93.000001"
        self.assertEqual(solve(self.first)["reorder_point"], 7)

    def test_hundred_percent_does_not_discard_tiny_tails(self):
        answer = solve({"model":"1", "demand":rows([0,1],[99.999999,0.000001]),
                        "lead_time":"100", "service_level":"100"})
        self.assertEqual(answer["reorder_point"],100)

    def test_zero_lead_time(self):
        self.first["lead_time"] = "0"
        answer = solve(self.first)
        self.assertEqual((answer["mean"], answer["reorder_point"], answer["safety_stock"]), (0,0,0))

    def test_deterministic_demand(self):
        self.first.update(demand=rows([7],[100]),lead_time="3",service_level="99")
        answer = solve(self.first)
        self.assertEqual((answer["mean"], answer["reorder_point"], answer["safety_stock"]), (21,21,0))

    def test_duplicate_rows_merge_and_zero_probabilities_drop(self):
        self.assertEqual(distribution(rows([1,1,9],[20,80,0]),"demand"),{F(1):F(1)})

    def test_nonnegative_safety_stock_constraint(self):
        self.first.update(demand=rows([0,10],[90,10]),lead_time="1",service_level="10")
        answer = solve(self.first)
        self.assertEqual(answer["quantile"],0)
        self.assertEqual(answer["reorder_point"],1)
        self.assertEqual(answer["safety_stock"],0)
        self.assertTrue(answer["baseline_applied"])

    def test_decimal_quantities_exact(self):
        self.first.update(demand=rows(["0.1","0.2"],[50,50]),lead_time="2",goods="divisible",service_level="75")
        answer = solve(self.first)
        self.assertEqual((answer["mean"],answer["reorder_point"],answer["safety_stock"]),(0.3,0.3,0))

    def test_divisible_cost_baseline_and_tie(self):
        self.third.update(demand=rows([0,10],[50,50]),goods="divisible",holding_cost="25000",shortage_cost="5000")
        answer=solve(self.third)
        self.assertEqual(answer["reorder_point"],5)
        self.assertEqual(answer["safety_stock"],0)
        self.assertEqual(answer["total_cost"],62500)
        self.third["holding_cost"]="12500"  # Entire [5,10] is optimal.
        answer=solve(self.third)
        self.assertEqual(answer["reorder_point"],5)
        self.assertTrue(all(row["best"] for row in answer["scenarios"]))

    def test_fractional_order_count(self):
        self.third.update(annual_demand="10",order_quantity="3")
        answer=solve(self.third)
        self.assertEqual(answer["orders"],float(F(10,3)))

    def test_persian_and_arabic_numbers(self):
        self.first.update(demand=rows(["۱","۲"],["۲۰","۸۰"]),lead_time="٢",service_level="۹۵")
        self.assertEqual(solve(self.first)["mean"],3.6)
        self.third["annual_demand"]="۱۰٬۰۰۰"
        self.assertEqual(solve(self.third)["orders"],5)

    def test_invalid_inputs(self):
        for field,value in [("lead_time","1.5"),("lead_time","-1"),("lead_time","101"),
                            ("service_level","0"),("service_level","101"),("service_level","NaN"),
                            ("service_level","Infinity"),("service_level","1e-100000")]:
            with self.subTest(field=field,value=value), self.assertRaises(InputError):
                solve({**self.first,field:value})
        for values,ps in [([1,2],[20,70]),([1,-2],[50,50]),([1,2],[-1,101]),([1,2],[50,49.999999]),([1,2],[0,0])]:
            with self.subTest(values=values,ps=ps), self.assertRaises(InputError):
                solve({**self.first,"demand":rows(values,ps)})
        for field in ["annual_demand","order_quantity"]:
            with self.assertRaises(InputError):solve({**self.third,field:"0"})

    def test_decimal_countable_goods_rejected(self):
        with self.assertRaises(InputError):solve({**self.first,"demand":rows(["0.5"],[100])})

    def test_resource_guard(self):
        data={"model":"1", "demand":rows([1,1000,1000000],[30,30,40]), "lead_time":"100", "service_level":"95"}
        with self.assertRaises(InputError):solve(data)

    def test_zero_costs_choose_smallest_feasible_reorder(self):
        answer=solve({**self.third,"holding_cost":"0","shortage_cost":"0"})
        self.assertEqual(answer["reorder_point"],75)
        self.assertEqual(answer["total_cost"],0)

    def test_lead_distribution_contains_zero(self):
        self.second["lead"]=rows([0,2],[50,50])
        answer=solve(self.second)
        self.assertEqual(answer["mean"],1.3)


if __name__ == "__main__":
    unittest.main()
