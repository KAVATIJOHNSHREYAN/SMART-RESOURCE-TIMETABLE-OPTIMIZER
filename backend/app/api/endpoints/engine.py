from pydantic import BaseModel
from typing import List, Dict, Any, Literal
from fastapi import APIRouter
from ...engine.constraints import ConstraintEngine
from ...engine.analytics import TimetableAnalytics
from ...engine.genetic_algorithm import TimetableOptimizer

router = APIRouter()


class ValidationRequest(BaseModel):
    entries: List[Dict[str, Any]]
    slots_per_day: int = 7


@router.post("/validate")
def validate_timetable(request: ValidationRequest):
    """
    Validate a provided timetable layout against hard and soft constraints.
    """
    engine = ConstraintEngine(request.entries, slots_per_day=request.slots_per_day)
    return engine.evaluate_score()


class GenerationRequest(BaseModel):
    requirements: List[Dict[str, Any]]
    time_slots: List[int]
    rooms: List[int]
    faculty: List[int]
    generations: int = 40
    population_size: int = 50
    algorithm: Literal["hybrid", "ga", "sa"] = "hybrid"
    slots_per_day: int = 7


@router.post("/generate")
def generate_timetable(request: GenerationRequest):
    """
    Run the selected Computational Intelligence metaheuristic (Hybrid Memetic GA,
    Genetic Algorithm, or Simulated Annealing) and return the optimized schedule,
    constraint report, evolutionary convergence history, and resource analytics.
    """
    optimizer = TimetableOptimizer(
        requirements=request.requirements,
        time_slots=request.time_slots,
        rooms=request.rooms,
        faculty=request.faculty,
        slots_per_day=request.slots_per_day,
    )

    result = optimizer.run(
        ngen=request.generations,
        pop_size=request.population_size,
        algorithm=request.algorithm,
    )

    analyzer = TimetableAnalytics(
        entries=result["schedule"],
        total_time_slots=len(request.time_slots),
        total_rooms=len(request.rooms),
        total_faculty=len(request.faculty),
    )
    result["analytics"] = analyzer.analyze()
    return result


@router.post("/compare")
def compare_algorithms(request: GenerationRequest):
    """
    Benchmark Genetic Algorithm (GA), Simulated Annealing (SA), and Hybrid Memetic GA
    on the exact same scheduling problem for Computational Intelligence analysis.
    """
    results = []
    for algo in ("ga", "sa", "hybrid"):
        optimizer = TimetableOptimizer(
            requirements=request.requirements,
            time_slots=request.time_slots,
            rooms=request.rooms,
            faculty=request.faculty,
            slots_per_day=request.slots_per_day,
        )
        res = optimizer.run(
            ngen=request.generations,
            pop_size=request.population_size,
            algorithm=algo,
        )
        results.append(
            {
                "algorithm": res["algorithm"],
                "algorithm_label": res["algorithm_label"],
                "metrics": res["metrics"],
                "history": res["history"],
            }
        )

    best = max(results, key=lambda r: (r["metrics"]["fitness"], -r["metrics"]["execution_time_ms"]))
    return {
        "winner": best["algorithm_label"],
        "comparisons": results,
    }


class AnalyticsRequest(BaseModel):
    entries: List[Dict[str, Any]]
    total_time_slots: int
    total_rooms: int
    total_faculty: int


@router.post("/analytics")
def analyze_timetable(request: AnalyticsRequest):
    analyzer = TimetableAnalytics(
        entries=request.entries,
        total_time_slots=request.total_time_slots,
        total_rooms=request.total_rooms,
        total_faculty=request.total_faculty,
    )
    return analyzer.analyze()
