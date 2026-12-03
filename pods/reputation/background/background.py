import json
from functools import lru_cache
from pathlib import Path

from pods.models import Education, Experience, Interest, RegionInfo, User

# source data sets
# region_info https://corgis-edu.github.io/corgis/json/state_crime/
STATE_CRIME_DATA_PATH = Path(__file__).resolve().parent / "2019_ranked_state_crime.json"
NUMBER_OF_RANKED_STATES = 52


def get_reputation_from_background(user: User):
    education = user.education.all()
    experience = user.experiences.all()
    interests = user.interests.all()
    try:
        # 1:1 relationship, the reverse accessor returns the object itself
        region_info = user.region_info
    except RegionInfo.DoesNotExist:
        region_info = None

    total_score = 0

    if education:
        total_score += determine_edu_score(education)
    if experience:
        total_score += determine_exp_score(experience)
    if interests:
        total_score += determine_interest_score(interests)
    if region_info:
        total_score += determine_region_info_score(region_info)

    return total_score


def determine_edu_score(education: list[Education]):
    has_bachelors = False
    for edu in education:
        name = edu.institution_name or ""
        if "University" in name or "College" in name:
            has_bachelors = True

    if has_bachelors:
        return 25
    else:
        if len(education) > 0:
            return 15
        return 10


def determine_exp_score(experience: list[Experience]):
    return 0


def determine_interest_score(interests: list[Interest]):
    return 0


@lru_cache(maxsize=1)
def _state_crime_ranks() -> dict[str, int]:
    with open(STATE_CRIME_DATA_PATH) as f:
        return {row["State"]: row["Rank"] for row in json.load(f)}


def determine_region_info_score(region_info: RegionInfo):
    crime_rank = _state_crime_ranks().get(region_info.state)
    if crime_rank is None:
        return 0
    return (NUMBER_OF_RANKED_STATES - crime_rank) / NUMBER_OF_RANKED_STATES * 25
