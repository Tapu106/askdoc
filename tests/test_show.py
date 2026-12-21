"""Step 8 and 8b tests: askdoc/answer/show.py (turning step 7's result into the final text).
Case and requirement ids (C1, R3, ...) refer to steps/08-show.md; tests named test_8b_...
refer to steps/08b-quote.md.
"""

from askdoc import config
from askdoc.answer.ask import Answer
from askdoc.answer.show import best_quote, format_answer, quote
from askdoc.ingest.chunk import Piece
from askdoc.store.search import NOT_FOUND, Result

PAYMENT = Result(
    0.77,
    Piece(
        "sample_clean.pdf",
        1,
        2,
        "Payment",
        "বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা। Payment is made on the 10th of each month.",
    ),
)
RENEWAL = Result(
    0.60,
    Piece("sample_clean.pdf", 3, 3, "Renewal", "Renewal requires a CGPA of 3.50."),
)
NO_HEADING = Result(0.58, Piece("notes.pdf", 2, 1, "", "Library opens at 9 am."))
SAME_PAGE = Result(0.56, Piece("sample_clean.pdf", 1, 3, "Payment", "Late payment is not allowed."))


def test_c1_r1_answer_then_sources() -> None:
    text = format_answer(Answer(True, "৫,০০০ টাকা [1]।", (1,)), [PAYMENT, RENEWAL])
    assert text == (
        "৫,০০০ টাকা [1]।\n"
        "\n"
        "Sources:\n"
        '[1] sample_clean.pdf, page 1 (Payment): "বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা।"'
    )


def test_r1_heading_left_out_when_missing() -> None:
    text = format_answer(Answer(True, "At 9 am [1].", (1,)), [NO_HEADING])
    assert text.endswith('[1] notes.pdf, page 2: "Library opens at 9 am."')


def test_c2_r4_not_found_is_exact() -> None:
    assert format_answer(Answer(False, "", ()), [PAYMENT]) == NOT_FOUND
    assert format_answer(Answer(False, "", ()), []) == NOT_FOUND
    assert NOT_FOUND == "Not found in the document"


def test_c3_r3_citation_to_a_piece_not_given_is_removed_and_noted() -> None:
    text = format_answer(Answer(True, "৫,০০০ টাকা [1], CGPA 3.50 [7].", (1,)), [PAYMENT, RENEWAL])
    assert text.startswith("৫,০০০ টাকা [1], CGPA 3.50.\n")
    assert "[7]" not in text.split("\n")[0]
    assert "(removed citation [7]: no such piece)" in text
    assert "[2]" not in text and "page 3" not in text


def test_c4_found_without_any_citation_is_not_found() -> None:
    assert format_answer(Answer(True, "It is 5,000 taka.", ()), [PAYMENT]) == NOT_FOUND
    assert format_answer(Answer(True, "It is 5,000 taka [9].", ()), [PAYMENT]) == NOT_FOUND


def test_c5_same_page_listed_once_with_both_numbers() -> None:
    answer = Answer(True, "Paid monthly [1], never late [2], renew yearly [3].", (1, 2, 3))
    lines = format_answer(answer, [PAYMENT, SAME_PAGE, RENEWAL]).split("\n")
    sources = lines[lines.index("Sources:") + 1 :]
    assert len(sources) == 2
    assert sources[0] == '[1][2] sample_clean.pdf, page 1 (Payment): "Late payment is not allowed."'
    assert sources[1].startswith("[3] sample_clean.pdf, page 3 (Renewal):")


def test_c6_r2_sources_in_answer_order_then_extra_cited() -> None:
    answer = Answer(True, "CGPA 3.50 [2], paid on the 10th [1].", (1, 2))
    sources = format_answer(answer, [PAYMENT, RENEWAL, NO_HEADING]).split("Sources:\n")[1]
    assert [line[:3] for line in sources.split("\n")] == ["[2]", "[1]"]

    only_cited = Answer(True, "Paid on the 10th, CGPA 3.50 [2].", (1, 2))
    sources = format_answer(only_cited, [PAYMENT, RENEWAL]).split("Sources:\n")[1]
    assert [line[:3] for line in sources.split("\n")] == ["[2]", "[1]"]


def test_c6_cited_but_not_marked_in_text_still_counts() -> None:
    text = format_answer(Answer(True, "Paid on the 10th.", (1,)), [PAYMENT])
    assert text.startswith("Paid on the 10th.\n\nSources:\n[1] sample_clean.pdf, page 1")


def test_repeated_marker_gives_one_source() -> None:
    text = format_answer(Answer(True, "a [1], b [1].", (1,)), [PAYMENT])
    assert text.count("sample_clean.pdf") == 1


def test_c7_short_quote_kept_whole_and_whitespace_joined() -> None:
    assert quote("Hostel fees are paid every month:\nসিঙ্গেল রুম: মাসিক ৩,৫০০ টাকা") == (
        "Hostel fees are paid every month: সিঙ্গেল রুম: মাসিক ৩,৫০০ টাকা"
    )


def test_c7_long_quote_cut_at_a_word_with_ellipsis() -> None:
    english = "The renewal form must be signed by the head of department " * 5
    bengali = "বৃত্তি প্রতি বছর নবায়ন করতে হবে এবং ফর্ম জমা দিতে হবে " * 5
    for text in (english, bengali):
        cut = quote(text)
        assert cut.endswith("…")
        assert len(cut) <= config.QUOTE_CHARS + 1
        body = cut[:-1]
        assert text.startswith(body) and text[len(body)] == " "  # ends on a whole word


# --- step 8b: quote the sentence that supports the answer ---------------------------------

HOSTEL = (
    "হোস্টেলে প্রবেশের শেষ সময় রাত ১০টা। Students must return to the hostel by 10 pm every night.\n"
    "Hostel fees are paid every month:\n"
    "সিঙ্গেল রুম: মাসিক ৩,৫০০ টাকা\n"
    "Shared room: 2,000 taka per month\n"
    "Mess advance: 1,500 taka, refunded when you leave"
)


def test_8b_c1_fact_in_the_middle_is_quoted() -> None:
    assert best_quote([HOSTEL], "A shared room costs 2,000 taka [1].") == (
        "Shared room: 2,000 taka per month"
    )


def test_8b_c2_bengali_digits_match_english_numbers() -> None:
    assert best_quote([HOSTEL], "The single room rent is 3,500 [1].") == (
        "সিঙ্গেল রুম: মাসিক ৩,৫০০ টাকা"
    )


def test_8b_c4_two_sentences_with_numbers_in_reading_order() -> None:
    answer = "Shared room 2,000 taka a month, single room 3,500 taka [1]."
    assert best_quote([HOSTEL], answer) == (
        "সিঙ্গেল রুম: মাসিক ৩,৫০০ টাকা … Shared room: 2,000 taka per month"
    )


def test_8b_c3_nothing_shared_falls_back_to_the_start() -> None:
    assert best_quote([HOSTEL], "ছাত্রাবাসে ধূমপান নিষিদ্ধ [1]।") == quote(HOSTEL)


def test_8b_c5_equal_scores_earlier_sentence_wins() -> None:
    assert best_quote(["Apply at the office. Pay at the office."], "office [1]") == (
        "Apply at the office."
    )


def test_8b_c6_long_sentence_cut_at_a_word() -> None:
    long = "The rule " + "word " * 40 + "is 7,777."
    cut = best_quote([long], "It is 7,777 [1].")
    assert cut.endswith("…") and len(cut) <= config.QUOTE_CHARS + 1
    assert long.startswith(cut[:-1])


def test_8b_r4_second_sentence_only_if_both_fit() -> None:
    one = "The first fee is 1,111 taka and it is paid by every student at the start of a term."
    two = "The second fee is 2,222 taka and it is paid by every student at the end of a term."
    assert len(one) + len(two) > config.QUOTE_CHARS
    assert best_quote([f"{one} {two}"], "Fees are 1,111 and 2,222 [1].") == one


def test_8b_c7_best_sentence_from_any_piece_on_the_page() -> None:
    assert best_quote(
        ["Apply here. Pay monthly.", "Late payment is not allowed."], "never late [2]"
    ) == ("Late payment is not allowed.")


def test_8b_c8_citation_markers_are_not_numbers() -> None:
    text = "Rule 1 applies here. Payment is made monthly."
    assert best_quote([text], "Payment is made monthly [1].") == "Payment is made monthly."


def test_8b_r2_short_words_ignored() -> None:
    text = "Office hours vary. A is B at C."
    assert best_quote([text], "A is B at C [1].") == quote(text)


def test_8b_r2_case_ignored() -> None:
    assert best_quote([HOSTEL], "SHARED ROOM [1]") == "Shared room: 2,000 taka per month"


def test_8b_rent_answer_end_to_end() -> None:
    """The real run that started step 8b: the source line now shows both prices."""
    piece = Result(0.43, Piece("sample_long.pdf", 1, 1, "Hostel Rules", HOSTEL))
    answer = Answer(
        True,
        "The rent for a single room is 3,500 taka per month, and for a shared room it is "
        "2,000 taka per month [1].",
        (1,),
    )
    assert format_answer(answer, [piece]).endswith(
        "[1] sample_long.pdf, page 1 (Hostel Rules): "
        '"সিঙ্গেল রুম: মাসিক ৩,৫০০ টাকা … Shared room: 2,000 taka per month"'
    )
