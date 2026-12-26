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


# OWNER RULE (Jimmy, Dec 25, 2026): "the stories have to be different, so it won't get boring". Every story gets another kind, another main person, another place
# and another use of what Jiho sees. The lists have different lengths, so the same mix comes back only after many weeks.
KINDS = ("something small grows until it is as big as the town", "a mystery: who did it? The answer is somebody nobody thought of", "a contest that gets completely out of hand", "a strange new person or animal comes to school",
         "an invention that works much too well", "a secret that everybody finds out", "a funny scary night", "a trip through the town that goes wrong at every stop", "a big mix-up: two people, two bags or two songs are switched",
         "one stupid rule that everybody has to follow for a day", "a rescue: something is stuck and more and more people get stuck with it")
STARS = ("Taeo", "Yuna", "Dojin", "Mina", "Jiho", "the principal", "Bin", "the rice cake lady")
WHERE = ("at school", "on the street with the shops", "at a big show", "in the hallway, and then all over town", "in the classroom at night", "on the hill with the tower, and on the street")
SEES = ("big", "small", "heart", "none", "small", "big", "none")


def mix(seed: int) -> dict:
    return {"kind": KINDS[seed % 11], "star": STARS[(seed * 3 + 1) % 8], "where": WHERE[(seed * 5 + 2) % 6], "sees": SEES[seed % 7]}


def others(name: str) -> str:
    """Words that never come up."""
    return HOLIDAYS


def of(day: dt.date) -> dict:
    return {"look": "spring", "name": REGULAR, "about": "a regular day of the band"}


def fresh(now: dict, seed: int) -> dict:
    """Every story starts from other ideas."""
    m = mix(seed)
    sees = {"big": "Jiho touches his ear, and a surprising number over a head is important in this story.", "small": "What Jiho sees is only one short joke in this story, not what it is about.",
            "heart": "Jiho sees a small pink heart with a very funny name or food in it, and it causes trouble.", "none": "Nobody looks at numbers or hearts in this story, it is about something completely different."}[m["sees"]]
    return now | {"sees": m["sees"], "about": f"THE KIND OF STORY: {m['kind']}. THE MAIN PERSON: {m['star']}. WHERE: {m['where']}. {sees} It is " + "a normal day of the band, at school, on the street of their Korean town or at a show, and one silly, crazy thing. Ideas to start from (take one, or invent something just as silly): " + "; ".join(random.Random(seed).sample(TOPICS, 6))}
