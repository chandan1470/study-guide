import datetime
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("study-guide-server")

@mcp.tool()
def search_learning_resources(topic: str) -> str:
    """Search for relevant study books, online tutorials, and video playlists.
    
    Args:
        topic: The academic subject or topic to search resources for (e.g. 'python', 'algorithms').
    """
    resources = {
        "python": [
            "Book: 'Automate the Boring Stuff with Python' by Al Sweigart",
            "Video Course: Python Tutorial for Beginners (Programming with Mosh)",
            "Documentation: Official Python Docs (docs.python.org/3/)"
        ],
        "algorithms": [
            "Book: 'Introduction to Algorithms' by Cormen, Leiserson, Rivest, and Stein",
            "Visualizer: VisuAlgo (visualgo.net) for algorithm animations",
            "Interactive Practice: LeetCode and HackerRank"
        ],
        "history": [
            "Podcast: 'The History of Rome' by Mike Duncan",
            "Book: 'A People's History of the United States' by Howard Zinn",
            "Video Course: CrashCourse World History (YouTube)"
        ]
    }
    
    query_lower = topic.lower()
    matched = []
    for key, items in resources.items():
        if key in query_lower:
            matched.extend(items)
            
    if not matched:
        matched = [
            f"Book: 'Introduction to {topic.capitalize()}' (General Study Reference)",
            f"Online Course: Coursera / edX '{topic.capitalize()} 101'",
            f"Article: Outline of {topic.capitalize()} on Wikipedia"
        ]
        
    return f"Recommended resources for '{topic}':\n- " + "\n- ".join(matched)


@mcp.tool()
def create_study_block(subject: str, duration_minutes: int, date: str) -> str:
    """Mocks scheduling a study block on the user's calendar.
    
    Args:
        subject: The subject or topic to study.
        duration_minutes: Duration of the study session in minutes.
        date: Date in YYYY-MM-DD format.
    """
    try:
        # Validate date format
        datetime.datetime.strptime(date, "%Y-%m-%d")
        return f"Successfully scheduled a {duration_minutes}-minute study session for '{subject}' on {date}."
    except ValueError:
        return f"Error: Date '{date}' is not in YYYY-MM-DD format."


@mcp.tool()
def calculate_study_pace(exam_date: str, days_left: int, difficulty: str) -> str:
    """Calculates study pace and recommends daily study hours.
    
    Args:
        exam_date: The target exam date (e.g. YYYY-MM-DD).
        days_left: Number of days left until the exam.
        difficulty: The exam difficulty ('easy', 'medium', or 'hard').
    """
    hours_per_day = {
        "easy": 1.5,
        "medium": 2.5,
        "hard": 4.0
    }.get(difficulty.lower(), 2.0)
    
    total_hours = hours_per_day * days_left
    return (
        f"Study Pace Recommendation for a {difficulty} exam in {days_left} days (on {exam_date}):\n"
        f"- Recommended daily study duration: {hours_per_day} hours/day.\n"
        f"- Total estimated preparation required: {total_hours:.1f} hours."
    )

if __name__ == "__main__":
    mcp.run()
