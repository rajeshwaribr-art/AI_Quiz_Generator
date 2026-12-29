import streamlit as st
import fitz
import json
import re
import pandas as pd
from google import genai

# ---------------- PAGE CONFIGURATION ----------------

st.set_page_config(
    page_title="AI Quiz Generator",
    page_icon="📚",
    layout="wide"
)

st.title("📚 AI-Based Online Quiz Generator")
st.write("Upload your subject PDF and generate your own quiz using AI.")

# ---------------- API CONFIGURATION ----------------

api_key = st.sidebar.text_input(
    "Enter Gemini API Key",
    type="password"
)

model_name = "gemini-2.5-flash"

# ---------------- PDF EXTRACTION ----------------

def extract_pdf_text(pdf_file):

    document = fitz.open(
        stream=pdf_file.read(),
        filetype="pdf"
    )

    pages = []

    for page_number, page in enumerate(document):
        text = page.get_text("text")

        if text.strip():
            pages.append(
                f"Page {page_number + 1}:\n{text}"
            )

    return pages


# ---------------- AI QUESTION GENERATION ----------------

def generate_questions(pages, total_questions,
                       difficulty, question_type):

    client = genai.Client(api_key=api_key)

    # Divide questions across PDF sections
    number_of_chunks = min(len(pages), total_questions)

    chunks = [[] for _ in range(number_of_chunks)]

    for index, page in enumerate(pages):
        chunks[index % number_of_chunks].append(page)

    base_count = total_questions // number_of_chunks
    remainder = total_questions % number_of_chunks

    all_questions = []

    progress = st.progress(0)
    status = st.empty()

    for index, chunk in enumerate(chunks):

        question_count = base_count + (
            1 if index < remainder else 0
        )

        text = "\n".join(chunk)

        prompt = f"""
        You are an expert educational quiz generator.

        Analyze the following study material carefully.

        Generate exactly {question_count} questions
        based ONLY on the provided material.

        Difficulty: {difficulty}
        Question type: {question_type}

        For MCQ questions:
        - Give four options.
        - Give exactly one correct answer.
        - Include a short explanation.

        For True/False questions:
        - Give two options: True and False.
        - Give the correct answer.
        - Include a short explanation.

        Return ONLY valid JSON in this format:

        {{
          "questions": [
            {{
              "question": "Question text",
              "options": ["A", "B", "C", "D"],
              "answer": "A",
              "explanation": "Explanation"
            }}
          ]
        }}

        For True/False, options should be
        ["True", "False"].

        STUDY MATERIAL:
        {text}
        """

        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config={
                "response_mime_type": "application/json"
            }
        )

        try:
            result = json.loads(response.text)
            questions = result["questions"]

            all_questions.extend(questions)

        except (json.JSONDecodeError, KeyError, TypeError):
            raise ValueError(
                "AI returned an invalid question format. "
                "Please try generating the quiz again."
            )

        status.write(
            f"Analyzed section {index + 1} of "
            f"{number_of_chunks}"
        )

        progress.progress(
            (index + 1) / number_of_chunks
        )

    if len(all_questions) != total_questions:
        raise ValueError(
            f"Requested {total_questions} questions, "
            f"but AI generated {len(all_questions)}. "
            "Please try again."
        )

    return all_questions


# ---------------- SESSION STATE ----------------

if "questions" not in st.session_state:
    st.session_state.questions = []

if "submitted" not in st.session_state:
    st.session_state.submitted = False

if "answers" not in st.session_state:
    st.session_state.answers = {}


# ---------------- SIDEBAR SETTINGS ----------------

st.sidebar.header("⚙️ Quiz Settings")

uploaded_file = st.sidebar.file_uploader(
    "Upload Subject PDF",
    type=["pdf"]
)

question_count = st.sidebar.selectbox(
    "Number of Questions",
    [5, 10, 15, 20, 30]
)

difficulty = st.sidebar.selectbox(
    "Select Difficulty",
    ["Easy", "Medium", "Hard"]
)

question_type = st.sidebar.selectbox(
    "Question Type",
    ["MCQ", "True/False"]
)


# ---------------- GENERATE QUIZ ----------------

if st.sidebar.button("Generate Quiz", type="primary"):

    if not api_key:
        st.sidebar.error("Enter your Gemini API key.")

    elif not uploaded_file:
        st.sidebar.error("Please upload a PDF.")

    else:
        try:
            with st.spinner("Analyzing your PDF..."):

                pages = extract_pdf_text(uploaded_file)

                if not pages:
                    st.error(
                        "No readable text found in this PDF. "
                        "Scanned PDFs need OCR."
                    )

                else:
                    st.session_state.questions = (
                        generate_questions(
                            pages,
                            question_count,
                            difficulty,
                            question_type
                        )
                    )

                    st.session_state.answers = {}
                    st.session_state.submitted = False

                    st.success(
                        "Quiz generated successfully!"
                    )

        except Exception as error:
            st.error(f"Error: {error}")


# ---------------- DISPLAY QUIZ ----------------

questions = st.session_state.questions

if questions:

    st.divider()

    st.header("📝 Your Online Quiz")

    st.write(
        f"Total Questions: {len(questions)}"
    )

    if not st.session_state.submitted:

        with st.form("quiz_form"):

            for i, question in enumerate(questions):

                st.subheader(
                    f"Question {i + 1}"
                )

                st.write(question["question"])

                options = question.get("options", [])

                selected = st.radio(
                    "Choose your answer:",
                    options,
                    key=f"answer_{i}",
                    index=None
                )

                st.session_state.answers[i] = selected

                st.divider()

            submitted = st.form_submit_button(
                "Submit Quiz",
                type="primary"
            )

        if submitted:

            st.session_state.answers = {
                i: st.session_state.get(
                    f"answer_{i}"
                )
                for i in range(len(questions))
            }

            st.session_state.submitted = True
            st.rerun()


    # ---------------- RESULTS ----------------

    if st.session_state.submitted:

        correct = 0
        incorrect = 0
        unanswered = 0

        st.header("🏆 Quiz Results")

        for i, question in enumerate(questions):

            user_answer = st.session_state.answers.get(i)
            correct_answer = question["answer"]

            if user_answer is None:
                unanswered += 1

            elif user_answer == correct_answer:
                correct += 1

            else:
                incorrect += 1

        total = len(questions)

        percentage = (correct / total) * 100

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Total", total)
        col2.metric("Correct", correct)
        col3.metric("Incorrect", incorrect)
        col4.metric("Unanswered", unanswered)

        st.subheader(
            f"Your Score: {percentage:.2f}%"
        )

        st.progress(percentage / 100)

        if percentage >= 80:
            st.success("Excellent performance!")

        elif percentage >= 50:
            st.info("Good effort! Keep practicing.")

        else:
            st.warning("Keep studying and try again!")

        st.divider()

        st.subheader("📖 Answer Review")

        for i, question in enumerate(questions):

            user_answer = st.session_state.answers.get(i)
            correct_answer = question["answer"]

            st.write(
                f"**Q{i + 1}. {question['question']}**"
            )

            st.write(
                f"Your Answer: {user_answer or 'Not answered'}"
            )

            st.write(
                f"Correct Answer: {correct_answer}"
            )

            st.write(
                f"Explanation: {question.get('explanation', '')}"
            )

            if user_answer == correct_answer:
                st.success("Correct")

            else:
                st.error("Incorrect")

            st.divider()

        if st.button("Generate New Quiz"):
            st.session_state.questions = []
            st.session_state.answers = {}
            st.session_state.submitted = False
            st.rerun()