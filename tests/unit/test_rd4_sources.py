from scripts.rd4_sources431 import official, overlap


def test_question_overlap_is_relative_to_question():
    assert overlap("甲乙丙", "乙丙丁戊") == 0.5
    assert overlap("", "甲乙") == 0


def test_invalid_answer_not_imputed():
    sample = {
        "data": [
            {
                "title": "示例",
                "paragraphs": [
                    {
                        "context": "此处只有旧名。",
                        "qas": [
                            {"question": "新名叫什么？", "answers": [{"text": "新名"}]}
                        ],
                    }
                ],
            }
        ]
    }
    assert not list(official(sample, "DRCD"))
