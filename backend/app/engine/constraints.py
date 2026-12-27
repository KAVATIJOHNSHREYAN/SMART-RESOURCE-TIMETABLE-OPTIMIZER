from typing import List, Dict, Any
from collections import defaultdict


class TimetableConflict:
    def __init__(self, conflict_type: str, message: str, severity: str = "HARD"):
        self.conflict_type = conflict_type
        self.message = message
        self.severity = severity

    def to_dict(self) -> Dict[str, str]:
        return {
            "type": self.conflict_type,
            "message": self.message,
            "severity": self.severity,
        }


class ConstraintEngine:
    """
    Evaluates a timetable against hard and soft Computational Intelligence constraints.
    Assumes time_slot_id is 0-indexed across days (default 7 slots/day: Mon=0..6, Tue=7..13, etc.).
    """

    def __init__(self, entries: List[Dict[str, Any]], slots_per_day: int = 7, max_faculty_daily: int = 4):
        self.entries = entries
        self.slots_per_day = max(1, slots_per_day)
        self.max_faculty_daily = max_faculty_daily
        self.conflicts: List[TimetableConflict] = []

    def evaluate(self) -> List[Dict[str, str]]:
        self.conflicts = []
        # Hard constraints
        self.check_faculty_double_booking()
        self.check_room_double_booking()
        self.check_student_group_overlap()
        # Soft constraints
        self.check_faculty_daily_limit()
        self.check_faculty_consecutive_fatigue()
        self.check_student_idle_gaps()

        return [c.to_dict() for c in self.conflicts]

    def evaluate_score(self) -> Dict[str, Any]:
        conflicts = self.evaluate()
        hard_count = sum(1 for c in conflicts if c["severity"] == "HARD")
        soft_count = sum(1 for c in conflicts if c["severity"] == "SOFT")
        score = max(0.1, 1000.0 - (hard_count * 200.0) - (soft_count * 15.0))
        return {
            "fitness": round(score, 2),
            "hard_conflicts": hard_count,
            "soft_conflicts": soft_count,
            "is_valid": hard_count == 0,
            "conflicts": conflicts,
        }

    def check_faculty_double_booking(self):
        """Hard constraint: A faculty member cannot teach two classes at the same time."""
        seen = set()
        for entry in self.entries:
            fac_id = entry.get("faculty_id")
            slot_id = entry.get("time_slot_id")
            key = (fac_id, slot_id)
            if fac_id is not None and key in seen:
                self.conflicts.append(
                    TimetableConflict(
                        "FACULTY_DOUBLE_BOOKING",
                        f"Faculty {fac_id} is double-booked at timeslot {slot_id}.",
                        "HARD",
                    )
                )
            seen.add(key)

    def check_room_double_booking(self):
        """Hard constraint: A room cannot be occupied by two classes at the same time."""
        seen = set()
        for entry in self.entries:
            room_id = entry.get("room_id")
            slot_id = entry.get("time_slot_id")
            key = (room_id, slot_id)
            if room_id is not None and key in seen:
                self.conflicts.append(
                    TimetableConflict(
                        "ROOM_DOUBLE_BOOKING",
                        f"Room {room_id} is double-booked at timeslot {slot_id}.",
                        "HARD",
                    )
                )
            seen.add(key)

    def check_student_group_overlap(self):
        """Hard constraint: A section (student group) cannot have two overlapping classes."""
        seen = set()
        for entry in self.entries:
            sec_id = entry.get("section_id")
            slot_id = entry.get("time_slot_id")
            key = (sec_id, slot_id)
            if sec_id is not None and key in seen:
                self.conflicts.append(
                    TimetableConflict(
                        "STUDENT_GROUP_OVERLAP",
                        f"Section {sec_id} has overlapping classes at timeslot {slot_id}.",
                        "HARD",
                    )
                )
            seen.add(key)

    def check_faculty_daily_limit(self):
        """Soft constraint: Faculty should not exceed max daily teaching hours."""
        daily_load = defaultdict(int)
        for entry in self.entries:
            fac_id = entry.get("faculty_id")
            slot_id = entry.get("time_slot_id")
            if fac_id is not None and isinstance(slot_id, int):
                day = slot_id // self.slots_per_day
                daily_load[(fac_id, day)] += 1

        for (fac_id, day), count in daily_load.items():
            if count > self.max_faculty_daily:
                self.conflicts.append(
                    TimetableConflict(
                        "FACULTY_DAILY_OVERLOAD",
                        f"Faculty {fac_id} has {count} classes on Day {day + 1} (recommended max {self.max_faculty_daily}).",
                        "SOFT",
                    )
                )

    def check_faculty_consecutive_fatigue(self):
        """Soft constraint: Avoid more than 3 consecutive teaching periods for a faculty member."""
        fac_day_slots = defaultdict(list)
        for entry in self.entries:
            fac_id = entry.get("faculty_id")
            slot_id = entry.get("time_slot_id")
            if fac_id is not None and isinstance(slot_id, int):
                day = slot_id // self.slots_per_day
                period = slot_id % self.slots_per_day
                fac_day_slots[(fac_id, day)].append(period)

        for (fac_id, day), periods in fac_day_slots.items():
            unique_sorted = sorted(set(periods))
            streak = 1
            for i in range(1, len(unique_sorted)):
                if unique_sorted[i] == unique_sorted[i - 1] + 1:
                    streak += 1
                    if streak == 4:
                        self.conflicts.append(
                            TimetableConflict(
                                "CONSECUTIVE_FACULTY_FATIGUE",
                                f"Faculty {fac_id} has 4+ consecutive classes on Day {day + 1}.",
                                "SOFT",
                            )
                        )
                        break
                else:
                    streak = 1

    def check_student_idle_gaps(self):
        """Soft constraint: Minimize large idle gaps (2+ free periods) between classes for a section."""
        sec_day_slots = defaultdict(list)
        for entry in self.entries:
            sec_id = entry.get("section_id")
            slot_id = entry.get("time_slot_id")
            if sec_id is not None and isinstance(slot_id, int):
                day = slot_id // self.slots_per_day
                period = slot_id % self.slots_per_day
                sec_day_slots[(sec_id, day)].append(period)

        for (sec_id, day), periods in sec_day_slots.items():
            unique_sorted = sorted(set(periods))
            for i in range(1, len(unique_sorted)):
                gap = unique_sorted[i] - unique_sorted[i - 1] - 1
                if gap >= 2:
                    self.conflicts.append(
                        TimetableConflict(
                            "STUDENT_IDLE_GAP",
                            f"Section {sec_id} has a {gap}-hour idle gap on Day {day + 1}.",
                            "SOFT",
                        )
                    )
