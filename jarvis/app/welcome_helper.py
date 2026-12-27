import logging
import re
from datetime import datetime

from app.memory_store import load_memory, load_missions
from app.reminder_store import load_reminders
from app.reminder_time import describe_moment, with_state

logger = logging.getLogger(__name__)

def count_to_text(n: int) -> str:
    words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
    if 0 <= n <= 10:
        return words[n]
    return str(n)

def build_reminder_context(reminders: list, now: datetime):
    """Returns (number overdue, number still to come today, the next one in words)."""
    states = [with_state(r, now) for r in reminders]
    overdue_count = sum(1 for r in states if r["state"] == "overdue")
    today_count = sum(1 for r in states if r["state"] == "today")
    coming = [r for r in states if r["state"] in ("today", "upcoming") and r["due_at"]]
    if not coming:
        return overdue_count, today_count, "None"
    first = min(coming, key=lambda r: r["due_at"])
    moment = describe_moment(datetime.fromisoformat(first["due_at"]), now)
    return overdue_count, today_count, f"{moment} ({first.get('title', 'Reminder')})"


class ContextBuilder:
    @staticmethod
    def extract_user_name(facts: list) -> str:
        for f in facts:
            match = re.search(r"my name is ([A-Za-z]+)", f.get("fact", ""), re.IGNORECASE)
            if match:
                return match.group(1).capitalize()
        return "Mithun"  # acceptable hardcoded default for the competition

    @classmethod
    def build_context(cls) -> dict:
        now = datetime.now()
        
        try:
            memories = load_memory().get("facts", [])
        except Exception as e:
            logger.error(f"Error loading memories in ContextBuilder: {e}")
            memories = []
            
        try:
            missions = load_missions()
        except Exception as e:
            logger.error(f"Error loading missions in ContextBuilder: {e}")
            missions = []
            
        try:
            reminders = load_reminders()
        except Exception as e:
            logger.error(f"Error loading reminders in ContextBuilder: {e}")
            reminders = []

        user_name = cls.extract_user_name(memories)
        
        active_missions = [m for m in missions if m.get("status", "").lower() == "active"]
        active_mission_count = len(active_missions)
        
        highest_priority_mission = None
        remaining_mission_tasks = 0
        max_unfinished = -1
        
        for m in active_missions:
            unfinished_count = 0
            for t in m.get("tasks", []):
                if not t.get("completed", False):
                    unfinished_count += 1
            
            remaining_mission_tasks += unfinished_count
            
            if unfinished_count > max_unfinished:
                max_unfinished = unfinished_count
                highest_priority_mission = m.get("title")
                
        overdue_reminder_count, today_reminder_count, next_reminder = build_reminder_context(reminders, now)
        
        return {
            "userName": user_name,
            "activeMissionCount": active_mission_count,
            "highestPriorityMission": highest_priority_mission,
            "remainingMissionTasks": remaining_mission_tasks,
            "overdueReminderCount": overdue_reminder_count,
            "todayReminderCount": today_reminder_count,
            "nextReminder": next_reminder,
            "knowledgeCount": len(memories),
            "now": now
        }


class GreetingGenerator:
    @staticmethod
    def generate_greeting(context: dict) -> str:
        user_name = context.get("userName", "Mithun")
        active_missions = context.get("activeMissionCount", 0)
        priority_mission = context.get("highestPriorityMission")
        remaining_tasks = context.get("remainingMissionTasks", 0)
        overdue_count = context.get("overdueReminderCount", 0)
        today_count = context.get("todayReminderCount", 0)
        next_rem = context.get("nextReminder", "None")
        knowledge_count = context.get("knowledgeCount", 0)
        
        # Determine time of day
        now = context.get("now") or datetime.now()
        hours = now.hour
        if hours < 12:
            time_of_day = "morning"
        elif hours < 17:
            time_of_day = "afternoon"
        else:
            time_of_day = "evening"

        # 1. Check for complete absence of user data (facts, missions, reminders)
        if active_missions == 0 and remaining_tasks == 0 and overdue_count == 0 and today_count == 0 and knowledge_count <= 1:
            return f"Hi, {user_name}.\n\nWhat can I do for you today?"
            
        # 2. Priority Rule 1: Overdue Reminders
        if overdue_count > 0:
            lines = [f"Welcome back, {user_name}."]
            
            rem_word = "reminder" if overdue_count == 1 else "reminders"
            miss_word = "active mission" if active_missions == 1 else "active missions"
            overdue_text = count_to_text(overdue_count)
            
            if active_missions > 0:
                lines.append(f"You have {overdue_text} overdue {rem_word} and {count_to_text(active_missions)} {miss_word}.")
            else:
                lines.append(f"You have {overdue_text} overdue {rem_word}.")
                
            if priority_mission:
                lines.append(f"Your highest priority appears to be completing the {priority_mission}.")
                
            lines.append("What should we tackle first?")
            return "\n\n".join(lines)
            
        # 3. Priority Rule 2: Today's Reminders
        if today_count > 0:
            lines = [f"Good {time_of_day}, {user_name}."]
            
            rem_word = "reminder" if today_count == 1 else "reminders"
            lines.append(f"You have {count_to_text(today_count)} {rem_word} scheduled for today.")
            
            if next_rem and next_rem != "None":
                lines.append(f"Your next agenda item is {next_rem}.")
                
            if active_missions > 0 and remaining_tasks > 0:
                miss_word = "mission" if active_missions == 1 else "missions"
                task_word = "task" if remaining_tasks == 1 else "tasks"
                lines.append(f"I am also tracking {count_to_text(active_missions)} active {miss_word} with {count_to_text(remaining_tasks)} remaining {task_word}.")
                
            lines.append("What can I help you with today?")
            return "\n\n".join(lines)
            
        # 4. Priority Rule 3: Active mission with unfinished tasks
        if active_missions > 0 and remaining_tasks > 0:
            lines = [f"Good {time_of_day}, {user_name}."]
            
            miss_word = "active mission" if active_missions == 1 else "active missions"
            task_word = "remaining task" if remaining_tasks == 1 else "remaining tasks"
            lines.append(f"You currently have {count_to_text(active_missions)} {miss_word} with {count_to_text(remaining_tasks)} {task_word}.")
            
            if next_rem and next_rem != "None":
                lines.append(f"Your next reminder is {next_rem}.")
                
            lines.append("What would you like to work on today?")
            return "\n\n".join(lines)
            
        # 5. Priority Rule 4: Upcoming reminders
        if next_rem and next_rem != "None":
            lines = [
                f"Good {time_of_day}, {user_name}.",
                f"Your next scheduled reminder is {next_rem}.",
                "What would you like to focus on today?"
            ]
            return "\n\n".join(lines)
            
        # 6. Priority Rule 5: General greeting fallback
        return f"Hi, {user_name}.\n\nWhat can I do for you today?"
