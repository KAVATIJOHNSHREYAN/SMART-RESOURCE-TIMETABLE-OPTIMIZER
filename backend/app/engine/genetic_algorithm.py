import math
import random
import time
import numpy as np
from deap import base, creator, tools
from typing import List, Dict, Any, Tuple
from .constraints import ConstraintEngine


class TimetableOptimizer:
    """
    Computational Intelligence Timetable Optimizer supporting:
    - 'ga': Genetic Algorithm (DEAP evolutionary optimization with elitism)
    - 'sa': Simulated Annealing (probabilistic metaheuristic with geometric cooling)
    - 'hybrid': Memetic Algorithm (GA + Local Search conflict-repair operator)
    """

    def __init__(
        self,
        requirements: List[Dict[str, Any]],
        time_slots: List[int],
        rooms: List[int],
        faculty: List[int],
        slots_per_day: int = 7,
    ):
        self.requirements = requirements
        self.time_slots = time_slots
        self.rooms = rooms
        self.faculty = faculty
        self.slots_per_day = slots_per_day
        self.num_classes = len(self.requirements)

        if hasattr(creator, "FitnessMax"):
            del creator.FitnessMax
        if hasattr(creator, "Individual"):
            del creator.Individual

        creator.create("FitnessMax", base.Fitness, weights=(1.0,))
        creator.create("Individual", list, fitness=creator.FitnessMax)

        self.toolbox = base.Toolbox()
        self.toolbox.register("attr_time", random.choice, self.time_slots)
        self.toolbox.register("attr_room", random.choice, self.rooms)
        self.toolbox.register("attr_faculty", random.choice, self.faculty)

        self.toolbox.register(
            "individual",
            tools.initCycle,
            creator.Individual,
            (self.toolbox.attr_time, self.toolbox.attr_room, self.toolbox.attr_faculty),
            n=self.num_classes,
        )
        self.toolbox.register("population", tools.initRepeat, list, self.toolbox.individual)
        self.toolbox.register("evaluate", self.eval_timetable)
        self.toolbox.register("mate", tools.cxTwoPoint)
        self.toolbox.register("mutate", self.mutate_individual, indpb=0.12)
        self.toolbox.register("select", tools.selTournament, tournsize=3)

    def decode_individual(self, individual) -> List[Dict[str, Any]]:
        entries = []
        for i in range(self.num_classes):
            req = self.requirements[i]
            t_idx = i * 3
            entries.append(
                {
                    "section_id": req["section_id"],
                    "subject_id": req["subject_id"],
                    "time_slot_id": individual[t_idx],
                    "room_id": individual[t_idx + 1],
                    "faculty_id": individual[t_idx + 2],
                }
            )
        return entries

    def eval_timetable(self, individual) -> Tuple[float]:
        entries = self.decode_individual(individual)
        engine = ConstraintEngine(entries, slots_per_day=self.slots_per_day)
        result = engine.evaluate_score()
        return (result["fitness"],)

    def mutate_individual(self, individual, indpb: float):
        for i in range(self.num_classes):
            if random.random() < indpb:
                t_idx = i * 3
                mutation_type = random.choice([0, 1, 2])
                if mutation_type == 0:
                    individual[t_idx] = random.choice(self.time_slots)
                elif mutation_type == 1:
                    individual[t_idx + 1] = random.choice(self.rooms)
                else:
                    individual[t_idx + 2] = random.choice(self.faculty)
        return (individual,)

    def _local_repair(self, individual) -> None:
        """
        Memetic local-search operator: detects hard-conflicting genes and greedily
        reassigns time_slot/room/faculty to eliminate hard clashes.
        """
        used_fac = set()
        used_room = set()
        used_sec = set()

        for i in range(self.num_classes):
            t_idx = i * 3
            sec = self.requirements[i]["section_id"]
            slot = individual[t_idx]
            room = individual[t_idx + 1]
            fac = individual[t_idx + 2]

            if (fac, slot) in used_fac or (room, slot) in used_room or (sec, slot) in used_sec:
                # Try up to 12 random conflict-free assignments
                for _ in range(12):
                    cand_slot = random.choice(self.time_slots)
                    cand_room = random.choice(self.rooms)
                    cand_fac = random.choice(self.faculty)
                    if (
                        (cand_fac, cand_slot) not in used_fac
                        and (cand_room, cand_slot) not in used_room
                        and (sec, cand_slot) not in used_sec
                    ):
                        individual[t_idx] = cand_slot
                        individual[t_idx + 1] = cand_room
                        individual[t_idx + 2] = cand_fac
                        slot, room, fac = cand_slot, cand_room, cand_fac
                        break

            used_fac.add((fac, slot))
            used_room.add((room, slot))
            used_sec.add((sec, slot))

    def run_ga(self, ngen: int = 50, pop_size: int = 60, memetic: bool = False) -> Dict[str, Any]:
        start_time = time.perf_counter()
        pop = self.toolbox.population(n=pop_size)

        # Evaluate initial population
        for ind in pop:
            ind.fitness.values = self.toolbox.evaluate(ind)

        hof = tools.HallOfFame(2)
        hof.update(pop)
        history = []

        for gen in range(1, ngen + 1):
            offspring = self.toolbox.select(pop, len(pop) - 2)
            offspring = list(map(self.toolbox.clone, offspring))

            # Crossover
            for child1, child2 in zip(offspring[::2], offspring[1::2]):
                if random.random() < 0.65 and len(child1) >= 2:
                    self.toolbox.mate(child1, child2)
                    del child1.fitness.values
                    del child2.fitness.values

            # Mutation
            for mutant in offspring:
                if random.random() < 0.25:
                    self.toolbox.mutate(mutant)
                    del mutant.fitness.values

            # Memetic local repair on top 20% of offspring
            if memetic:
                for ind in offspring[: max(1, len(offspring) // 5)]:
                    self._local_repair(ind)
                    del ind.fitness.values

            # Evaluate invalid individuals
            invalid_ind = [ind for ind in offspring if not ind.fitness.valid]
            for ind in invalid_ind:
                ind.fitness.values = self.toolbox.evaluate(ind)

            # Elitism: carry forward HallOfFame
            elites = [self.toolbox.clone(e) for e in hof]
            pop[:] = offspring + elites
            hof.update(pop)

            fits = [ind.fitness.values[0] for ind in pop]
            best_ind = hof[0]
            best_eval = ConstraintEngine(
                self.decode_individual(best_ind), slots_per_day=self.slots_per_day
            ).evaluate_score()

            history.append(
                {
                    "generation": gen,
                    "best_fitness": round(max(fits), 2),
                    "avg_fitness": round(float(np.mean(fits)), 2),
                    "hard_conflicts": best_eval["hard_conflicts"],
                    "soft_conflicts": best_eval["soft_conflicts"],
                }
            )

            # Early stop if optimal (0 hard, 0 soft)
            if best_eval["hard_conflicts"] == 0 and best_eval["soft_conflicts"] == 0:
                break

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        best_schedule = self.decode_individual(hof[0])
        final_eval = ConstraintEngine(best_schedule, slots_per_day=self.slots_per_day).evaluate_score()

        return {
            "algorithm": "hybrid" if memetic else "ga",
            "algorithm_label": "Hybrid Memetic GA" if memetic else "Genetic Algorithm (DEAP)",
            "schedule": best_schedule,
            "conflicts": final_eval["conflicts"],
            "metrics": {
                "fitness": final_eval["fitness"],
                "hard_conflicts": final_eval["hard_conflicts"],
                "soft_conflicts": final_eval["soft_conflicts"],
                "is_valid": final_eval["is_valid"],
                "generations_run": len(history),
                "execution_time_ms": elapsed_ms,
            },
            "history": history,
        }

    def run_simulated_annealing(self, iterations: int = 300) -> Dict[str, Any]:
        start_time = time.perf_counter()
        current = self.toolbox.individual()
        current_score = self.eval_timetable(current)[0]
        best = list(current)
        best_score = current_score

        temp = 120.0
        cooling_rate = 0.985
        sample_every = max(1, iterations // 40)
        history = []

        for step in range(1, iterations + 1):
            neighbor = list(current)
            if self.num_classes > 0:
                idx = random.randrange(self.num_classes) * 3
                gene = random.choice([0, 1, 2])
                if gene == 0:
                    neighbor[idx] = random.choice(self.time_slots)
                elif gene == 1:
                    neighbor[idx + 1] = random.choice(self.rooms)
                else:
                    neighbor[idx + 2] = random.choice(self.faculty)

            neighbor_score = self.eval_timetable(neighbor)[0]
            delta = neighbor_score - current_score

            if delta > 0 or random.random() < math.exp(delta / max(temp, 1e-6)):
                current = neighbor
                current_score = neighbor_score
                if current_score > best_score:
                    best = list(current)
                    best_score = current_score

            temp *= cooling_rate

            if step % sample_every == 0 or step == iterations:
                best_eval = ConstraintEngine(
                    self.decode_individual(best), slots_per_day=self.slots_per_day
                ).evaluate_score()
                history.append(
                    {
                        "generation": step,
                        "best_fitness": round(best_score, 2),
                        "avg_fitness": round(current_score, 2),
                        "hard_conflicts": best_eval["hard_conflicts"],
                        "soft_conflicts": best_eval["soft_conflicts"],
                    }
                )
                if best_eval["hard_conflicts"] == 0 and best_eval["soft_conflicts"] == 0:
                    break

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        best_schedule = self.decode_individual(best)
        final_eval = ConstraintEngine(best_schedule, slots_per_day=self.slots_per_day).evaluate_score()

        return {
            "algorithm": "sa",
            "algorithm_label": "Simulated Annealing",
            "schedule": best_schedule,
            "conflicts": final_eval["conflicts"],
            "metrics": {
                "fitness": final_eval["fitness"],
                "hard_conflicts": final_eval["hard_conflicts"],
                "soft_conflicts": final_eval["soft_conflicts"],
                "is_valid": final_eval["is_valid"],
                "generations_run": len(history),
                "execution_time_ms": elapsed_ms,
            },
            "history": history,
        }

    def run(self, ngen: int = 50, pop_size: int = 60, algorithm: str = "hybrid") -> Dict[str, Any]:
        algo = (algorithm or "hybrid").lower()
        if algo == "sa":
            return self.run_simulated_annealing(iterations=max(150, ngen * 6))
        if algo == "ga":
            return self.run_ga(ngen=ngen, pop_size=pop_size, memetic=False)
        return self.run_ga(ngen=ngen, pop_size=pop_size, memetic=True)
