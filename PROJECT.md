# UniMate

UniMate is a local, single-student assistant with one agent and six skills. Students interact in English. Programming instruction, reference answers and career practice cover Python and Java. Task management, document review and descriptive CSV analysis support the student's daily work.

| Skill | Acceptance example |
|---|---|
| Daily Task Management | Add an assignment without a planned date, default it to today, reschedule by ID, retain the deadline, mark complete and recover the state after restart. |
| Self-Education | Diagnose a gap with a quiz, suggest prerequisites, teach from local notes, grade a new answer and offer a review task. |
| Information Assistant | Answer a reference question using relevant passages and identify their source. |
| Document Assistant | Read an explicitly attached text document or text-based PDF, answer or summarize it, and identify excerpt coverage. |
| Data Analysis Assistant | Report row count, numeric counts, missing and nonnumeric values, minimum, maximum and mean for a CSV. |
| Career and Skill Development | Produce a time-bounded study plan with measurable milestones for a Python or Java learner. |

The interface is an English terminal session and a one-shot CLI. Student tasks are private to the selected local data directory. Conversation and the current attachment live only in the running session. Retrieval is local and can be extended with teacher-approved notes.

The application uses Ollama with qwen3.5:4b and qwen3-embedding:4b. Docker runs the application and reuses the host model server. The existing task.py example remains directly executable.

## Architecture evidence

V2 Phase 2 extends this single-student architecture with a versioned SQLite profile, goals and milestones, goal-task links, and timestamped learning and task events. All six skills share the same student data service. The model can read a bounded personalization context. Python validates changes, computes assessment percentages and commits durable records. Profile and goal management are available in English CLI sessions and one-shot commands.

V2 Phase 3 extends Daily Task Management with task metadata, prerequisites, recurrence, overdue detection and deterministic daily and weekly planning. Proposals account for profile availability, fixed commitments, retained blocks, breaks and workload limits. The student reviews and applies proposals through the CLI. Replanning preserves started work and reports tasks that cannot fit.

V2 Phase 4 adds Python and Java learning paths, persistent quizzes, evidence-based progress and spaced review. Ollama explains curated lessons and can give qualitative feedback on written answers. Python grades objective items and computes mastery and review dates. The student explicitly accepts a review proposal before Task Management creates the task.

V2 Phase 6 adds academic document summaries, concepts, outlines, flashcards, quizzes, practice questions, requirements and exam preparation. Attachment text is treated as untrusted evidence and retains page or chunk references. Proposed objectives require approval and a deterministic schedule check.

The student confirmed that the supplied diagram is Architecture A from the teacher's lecture. In `Agent.ask`, the student's request and conversation context go to Qwen. The model interprets the goal and expresses its plan through tool selection. Python validates and executes the calls, records their results, and returns those observations to the planning step when another action is needed. The agent returns the collected results when the plan finishes. See archive/development/DECISIONS.md and archive/development/PROGRESS.md for the execution limits and verification evidence.

V2 Phase 9 keeps the same agent and six skills while making the Architecture A lifecycle explicit. A bounded structured plan validates tool contracts and dependencies before execution; subsequent planning receives observable results rather than hidden reasoning. Cross-skill workflows reuse Analytics, Self-Education, Document, Career and Task services. Recommendations and schedule/objective previews remain proposals: attached or retrieved content cannot authorize a tool, and durable task/goal/schedule changes retain their existing exact confirmation or explicit CLI apply boundary.

The 24 structured tool contracts require an 8192-token Ollama context. `UNIMATE_CONTEXT_LENGTH` configures this value from 8192 through 32768; the default is 8192. Explicit sequenced requests receive one bounded follow-up planning pass after the first successful observation, and the next action automatically depends on that completed step when the model omits dependency metadata.
