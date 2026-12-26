"""What the stories are about. K-Blox Town is always the same place: spring, cherry trees (the look the owner chose on Dec 25, 2026).
The stories are about the band, the school and the town, never about a holiday."""
import datetime as dt
import random

REGULAR = "a regular day"
LOOKS = ("spring",)
ONLY_CHRISTMAS = {"reindeer", "xmastree", "gingerbread", "sleigh", "candycane", "ornament", "easteregg", "snowman", "pumpkin", "beard"}       # things that do not belong in this town
HOLIDAYS = r"\b(christmas|xmas|santa|elf|elves|reindeer|new year|resolution|valentine|easter|halloween|thanksgiving|fourth of july)"
TOPICS = """the dance practice room with a mirror that dances better; the song that makes people float; lunch at school, and the last sausage; the bus that sings; a fan who is much too big; the microphone that says what you think; a new dance step that breaks the floor;
the talent show with one very strange guest; the fan letter from the pigeon; Taeo's lunch box is alive; Bin sleeps, and his dream comes out; the class president election; the school photo where everybody blinks; Dojin's hair wants its own channel; Dojin hires people to clap;
the number over a baby's head; the number over a chair; the principal's secret album; the rice cake lady was a star once; the karaoke room with no door; the convenience store at night, and who works there; an exam nobody studied for; the shoes that know every dance;
a robot in the band; the band gets one bodyguard, he is four years old; the light sticks take over; the elevator only goes to the next concert; Yuna's machine that makes songs out of anything; a rival band of cats; the hill with the tower that listens; the town choir of aunties;
a hairstyle that everybody copies; the uniform that does the homework; the longest line for one dumpling; a drum that makes thunder; the world's smallest fan club; the choreography that opens a door; a video with one view, and who watched it; the snack cart that follows them;
the day all numbers were upside down; everybody can see Jiho's number, only he can't; two people share one number; the number that is counting down; a crush on a vending machine; a heart with nobody's name in it; the teacher who trades bodies with the hamster; the music room ghost who sings too high"""
TOPICS = " ".join(TOPICS.split()).split("; ")


def others(name: str) -> str:
    """Words that never come up."""
    return HOLIDAYS


def of(day: dt.date) -> dict:
    return {"look": "spring", "name": REGULAR, "about": "a regular day of the band"}


def fresh(now: dict, seed: int) -> dict:
    """Every story starts from other ideas."""
    return now | {"about": "a normal day of the band, at school, on the street of their Korean town or at a show, and one silly, crazy thing. Ideas to start from (take one, or invent something just as silly): " + "; ".join(random.Random(seed).sample(TOPICS, 6))}
