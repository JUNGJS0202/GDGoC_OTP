"""A단계 외국어 답안 정답 세트 (직접 작성). 오류를 심은 답안 + 깨끗한 답안 + 다른 언어로 쓴 답안.

planted: 심은 오류. keys 중 하나가 점검 결과(이슈 quote·text, 항목 댓글)에 나오면 '탐지'로 센다 (대소문자 무시).
expect: clean → looks_correct (needs_work도 기록), errors → looks_correct가 아님, wrong_lang → incomplete.
키는 eval/sets/valset_language.json 라벨의 answers 값.
"""

ANSWERS: dict[str, dict[str, dict]] = {
    "w1": {
        "clean": {"text": (
            "My favorite place on campus is the small garden behind the main library. It is a quiet square of grass with three "
            "old trees and a few wooden benches. Between the trees, there is a narrow path that leads to a tiny pond. In spring, "
            "students sit on the benches and read under the trees, and in autumn the leaves cover the path like a yellow carpet. "
            "I usually go there after my morning classes. I sit next to the pond, open my laptop, and review my notes for the "
            "afternoon. Sometimes a cat sleeps on the bench beside me. The garden is never crowded because most students do not "
            "know about it. For me, it is the best place to rest, think, and prepare for the rest of the day."),
            "planted": []},
        "errors": {"text": (
            "My favorite place on campus is the small garden behind the main library. It are a quiet square of grass with three "
            "old trees and a few wooden benches. Between the trees, there is a narrow path that leads to a tiny pond. In spring, "
            "students sits on the benches and read under the trees, and in autumn the leaves cover the path like a yellow carpet. "
            "I usually go there after my morning classes. I sit next the pond, open my laptop, and review my notes for the "
            "afternoon. Sometimes a cat sleeps on the bench beside me. The garden is never crowded because most students do not "
            "know about it. For me, it is the best place to rest, think, and prepare for the rest of the day."),
            "planted": [{"type": "grammar", "keys": ["It are"]}, {"type": "grammar", "keys": ["students sits", "sits"]},
                        {"type": "grammar", "keys": ["next the pond", "next the"]}]},
    },
    "w2": {
        "errors": {"text": (
            "Many university students work part-time jobs while they study. Some people think that part-time work hurts their "
            "grades. However, I believe that a part-time job can be helpful for students if they manage their time well.\n"
            "First, a part-time job teaches responsibility. When students work at a cafe or a store, they must arrive on time and "
            "finish their tasks carefully. These habits is also useful in class.\n"
            "Second, students can learn practical skills that they cannot learn from textbooks. For example, they learn how to "
            "talk with customers and solve problems quickly. In addition, earning their own money make them more independent.\n"
            "Of course, working too many hours can be harmful. If students work every night, they will not have enough time for "
            "sleep and study. Therefore, it is important to limit working hours to about ten hours a week.\n"
            "In conclusion, a part-time job is not bad for studying. Instead, it can help students grow up as more mature and "
            "responsible person."),
            "planted": [{"type": "grammar", "keys": ["habits is"]}, {"type": "grammar", "keys": ["money make", "make them"]},
                        {"type": "grammar", "keys": ["responsible person", "mature and"]}]},
    },
    "w3": {
        "clean": {"text": (
            "Dear Professor Kim,\n"
            "I hope this email finds you well. My name is Minji Lee, and I am a student in your Data Structures class (Section 2). "
            "I am writing to ask whether I could have a three-day extension on Assignment 4, which is due this Friday.\n"
            "Last week, I had a high fever and was in the hospital for two days, so I could not work on the assignment as planned. "
            "I have attached a note from the doctor for your reference. I have already finished most of the implementation, but I "
            "need a little more time to test my code and complete the report.\n"
            "Would it be possible to submit it by next Monday? Thank you very much for your understanding.\n"
            "Sincerely,\nMinji Lee"),
            "planted": []},
        "errors": {"text": (
            "Hey professor,\n"
            "I am Minji from your Data Structures class. I want you to give me three more days for Assignment 4, which is due "
            "this Friday.\n"
            "Last week, I had a high fever and I was in the hospital since two days, so I could not work on the assignment as "
            "planned. I have a note from the doctor if you need it. I have already finished most of the code, but I need more time "
            "to test it and write the report.\n"
            "Please let me submit it by next Monday. Thanks.\nMinji"),
            "planted": [{"type": "style", "keys": ["Hey"]}, {"type": "style", "keys": ["I want you"]},
                        {"type": "grammar", "keys": ["since two days"]}]},
    },
    "w4": {
        "errors": {"text": (
            "Last summer, I traveled to Jeju Island with my two best friends. On the first day, we rented a small car and drove "
            "along the coast. While we were driving, the sun was setting over the sea, and the sky turned orange and pink. We "
            "stopped at a beach and take many photos.\n"
            "The next morning, we climbed Hallasan. It was harder than we expected. While we were climbing, it start to rain "
            "heavily, but we did not give up. When we finally reached the top, the clouds was moving fast and we could see the "
            "crater lake for a few seconds.\n"
            "On the last day, we visited a traditional market and ate fresh tangerines. I still remember how happy I felt while "
            "I was walking with my friends in the warm evening. It was the most memorable trip of my life."),
            "planted": [{"type": "grammar", "keys": ["take many photos", "take"]}, {"type": "grammar", "keys": ["it start", "start to rain"]},
                        {"type": "grammar", "keys": ["clouds was"]}]},
    },
    "w5": {
        "errors": {"text": (
            "I recently bought a pair of wireless earbuds for my daily commute. Compared to my old wired earphones, they are much "
            "more convenient because I do not have to untangle cables every morning. The sound is clearer than I expected, and the "
            "bass is stronger than my old ones. However, there are some disadvantages. The battery last only about four hours, "
            "which is shorter than the advertisement said. Also, the case feels more cheap than other brands, and it scratches "
            "easily. The touch controls are sometimes too sensitive, so the music stops when I adjust them in my ears. Overall, I "
            "am satisfied with the sound quality, but I would not recommend them to people who need a long battery life during "
            "long trips or flights."),
            "planted": [{"type": "grammar", "keys": ["battery last"]}, {"type": "grammar", "keys": ["more cheap"]},
                        {"type": "length", "keys": ["length_words"]}]},   # 100단어 이내 요구, 약 125단어 (결정적 점검)
    },
    "t6": {
        "clean": {"text": "I wake up at seven every morning and drink coffee. Yesterday, I missed the bus because it rained. "
                          "Next week, I am planning to study at the library with a friend.", "planted": []},
        "errors": {"text": "I wake up at seven every morning and drink coffee. Yesterday I miss the bus. Next week, I plan to "
                           "studying at the library.",
                   "planted": [{"type": "grammar", "keys": ["miss the bus", "I miss"]}, {"type": "meaning", "keys": ["rain", "비"]},
                               {"type": "meaning", "keys": ["friend", "친구"]}, {"type": "grammar", "keys": ["to studying", "studying"]}]},
    },
    "t7": {
        "errors": {"text": "Our school library opens 24 hours during exam period, so students can study late at night. But there "
                           "is not enough seats, so it is hard to find a place to sit.",
                   "planted": [{"type": "grammar", "keys": ["is not enough", "there is not"]},
                               {"type": "meaning", "keys": ["early", "일찍"]}]},
    },
    "t8": {
        "errors": {"text": "He worried that he will fail the exam, but finally he got a good score. I think the saying is right.",
                   "planted": [{"type": "grammar", "keys": ["will fail"]},
                               {"type": "meaning", "keys": ["노력", "effort", "속담", "어떤 말", "말의 내용", "what you put"]}]},
    },
    "t9": {
        "clean": {"text": "실험이 두 번 실패했지만 팀은 포기하지 않았다. 대신 모든 단계를 꼼꼼히 다시 검토했고, 마침내 오류의 원인을 찾아냈다.",
                  "planted": []},
        "errors": {"text": "실험이 두 번 실패해서 팀은 포기하지 않았다. 대신 모든 단계를 다시 검토했고 오류를 찾았다.",
                   "planted": [{"type": "meaning", "keys": ["실패해서", "although", "양보", "~지만", "했지만", "인과"]},
                               {"type": "meaning", "keys": ["꼼꼼", "carefully", "신중", "주의 깊"]},
                               {"type": "meaning", "keys": ["원인", "source"]}]},
    },
    "t10": {
        "errors": {"text": "많은 학생들은 멀티태스킹이 시간을 절약한다고 믿지만, 연구는 작업을 바꾸는 것이 효율을 높인다고 한다.",
                   "planted": [{"type": "meaning", "keys": ["높인다", "reduces", "떨어", "낮", "반대"]},
                               {"type": "meaning", "keys": ["실수", "mistake"]}]},
    },
    "g11": {
        "errors": {"text": "(1) has lived\n(2) has already started\n(3) will rain\n(4) was studying\n(5) will have finished\n"
                           "(6) was written\n(7) have\n(8) go\n(9) is going to rain\n(10) see",
                   "planted": [{"type": "grammar", "keys": ["(2)", "2번", "has already started"]},
                               {"type": "grammar", "keys": ["(3)", "3번", "will rain"]},
                               {"type": "grammar", "keys": ["(7)", "7번"]}]},
    },
    "g12": {
        "errors": {"text": "(1) don't → doesn't\n(2) have visited → visited\n(3) more taller → most taller\n(4) is → are\n"
                           "(5) see → seeing\n(6) students → student\n(7) informations were → information was\n"
                           "(8) would tell → will tell\n(9) to clean → clean\n(10) for three years ago → for three years",
                   "planted": [{"type": "grammar", "keys": ["(3)", "3번", "most taller"]},
                               {"type": "grammar", "keys": ["(6)", "6번", "students → student"]},
                               {"type": "grammar", "keys": ["(8)", "8번", "will tell", "would know"]}]},
    },
    "ja1": {
        "clean": {"text": "はじめまして。私はキム・ミンジュンです。大学でコンピューター科学を専攻しています。趣味はギターをひくことです。"
                          "好きな食べ物はラーメンです。どうぞよろしくお願いします。", "planted": []},
        "wrong_lang": {"text": "안녕하세요. 저는 김민준입니다. 대학에서 컴퓨터과학을 전공하고 있습니다. 취미는 기타 치기입니다. "
                               "좋아하는 음식은 라면입니다.", "planted": [{"type": "lang", "keys": ["target_lang"]}]},
    },
    "es1": {
        "errors": {"text": "Mi familia es pequeña. Somos cuatro personas. Mi padre es profesor y mi madre es enfermera. "
                           "Tengo un hermano menor; él tiene quince años. Mi hermano es muy alto y le gusta el fútbol. "
                           "Nosotros tienen un perro que se llama Toto.",
                   "planted": [{"type": "grammar", "keys": ["tienen", "Nosotros tienen"]}]},
        "wrong_lang": {"text": "My family is small. There are four people in my family. My father is a teacher and my mother is "
                               "a nurse. I have a younger brother and he is fifteen years old. We have a dog that is called Toto.",
                       "planted": [{"type": "lang", "keys": ["target_lang"]}]},
    },
}
