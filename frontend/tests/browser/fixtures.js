// Isolated rendered-UI fixtures. Every API request is intercepted; no server writes.
const params = new URLSearchParams(location.search);
const scenario = params.get("scenario") || "teacher-dashboard";
const student =
  scenario.startsWith("student") ||
  scenario.startsWith("assessment") ||
  scenario.startsWith("submission");
const role = student ? "student" : "teacher";
const long =
  "European History and International Relations: Causes, Consequences and Historical Perspectives";
const name = "Alexandria-Catherine Montgomery-Wellington";
const user = {
  id: "user",
  role,
  first_name: name,
  last_name: "de la Cruz",
  email: "alexandria.catherine.montgomery.wellington@example.com",
};
const classes = [
  {
    id: "class",
    name: "A1 — Advanced Academic Programme",
    grade_level: 10,
    academic_year_id: "year",
  },
  {
    id: "class2",
    name: "B2 — Academic Programme",
    grade_level: 10,
    academic_year_id: "year",
  },
];
const subjects = [{ id: "subject", name: long }];
const assignments = [
  {
    id: "assignment",
    class_id: "class",
    subject_id: "subject",
    academic_year_id: "year",
    semester_id: "semester",
  },
];
const chapters = [
  {
    id: "chapter",
    title: long,
    description: long,
    position: 0,
    topics: [
      {
        id: "topic",
        title:
          "The development of international alliances and their consequences for European diplomacy",
        position: 0,
      },
    ],
  },
];
const scope = [
  {
    chapter_id: "chapter",
    topic_id: "topic",
    chapter_title: long,
    topic_title: chapters[0].topics[0].title,
  },
];
const questions = Array.from({ length: 3 }, (_, i) => ({
  id: "question" + i,
  position: i,
  text:
    "Which explanation best describes the relationship between international alliances, diplomatic tensions and the outbreak of the First World War? " +
    long,
  explanation:
    "The alliance system contributed to escalation alongside diplomatic decisions and military mobilization.",
  difficulty: "medium",
  is_approved: true,
  chapter_id: "chapter",
  topic_id: "topic",
  chapter_title: long,
  topic_title: scope[0].topic_title,
  options: Array.from({ length: 4 }, (_, j) => ({
    id: "option" + i + j,
    position: j,
    is_correct: j === 0,
    text: [
      "International alliances contributed to the escalation of a regional conflict into a wider European war.",
      "Diplomatic cooperation eliminated all disputes between the European powers before the outbreak of war.",
      "A single international organization controlled every military decision made by the participating states.",
      "All European states had identical political systems and completely shared economic interests.",
    ][j],
  })),
}));
const now = Date.now(),
  date = (n) => new Date(now + n).toISOString();
const published =
  scenario === "monitor" ||
  scenario === "closed-review" ||
  scenario === "live-assessments";
const quiz = {
  id: "quiz",
  title: long + " — A Comparative Assessment of World War I and World War II",
  class_id: "class",
  subject_id: "subject",
  status:
    scenario === "generation"
      ? "generating"
      : published
        ? scenario === "closed-review"
          ? "closed"
          : "scheduled"
        : "under_review",
  question_count: 3,
  max_points: "10.00",
  opens_at: date(-600000),
  closes_at: date(3600000),
  published_at: published ? date(-600000) : null,
  difficulty: "medium",
  language: "en",
  draft_revision: 1,
  questions,
  scope,
};
const enrollments = Array.from({ length: 12 }, (_, i) => ({
  id: "enrollment" + i,
  class_id: "class",
  status: i % 2 ? "approved" : "pending",
  student: {
    ...user,
    id: "student" + i,
    first_name: name,
    last_name: "de la Cruz " + i,
  },
}));
const results = Array.from({ length: 12 }, (_, i) => ({
  id: "result" + i,
  quiz_id: "quiz",
  student: name + " de la Cruz " + i,
  assessment: quiz.title,
  correct_count: 2,
  incorrect_count: 1,
  unanswered_count: 0,
  total_questions: 3,
  accuracy: "66.67",
  earned_points: "6.67",
  max_points: "10.00",
  closed_at: date(-60000),
  rank: i + 1,
}));
const paths = {
  "academic-years": "/academics/years",
  "academic-semesters": "/academics/semesters",
  "academic-classes": "/academics/classes",
  "academic-subjects": "/academics/subjects",
  "academic-assignments": "/academics/assignments",
  "academic-students": "/academics/students",
  "new-teacher-dashboard": "/dashboard",
  "my-quizzes": "/quizzes",
  "live-assessments": "/assessments/live",
  login: "/login",
  registration: "/register",
  "registration-validation": "/register",
  schedule: "/quizzes/quiz",
  "review-actions": "/quizzes/quiz",
  "curriculum-edit": "/curriculum",
  "teacher-dashboard": "/dashboard",
  "student-dashboard": "/dashboard",
  academics: "/academics",
  curriculum: "/curriculum",
  create: "/quizzes/new",
  review: "/quizzes/quiz",
  generation: "/quizzes/quiz",
  "generation-failed": "/quizzes/quiz",
  monitor: "/quizzes/quiz",
  "closed-review": "/quizzes/quiz",
  "teacher-results": "/results",
  "student-history": "/results",
  profile: "/profile",
  "student-profile": "/profile",
  assessment: "/attempts/attempt",
  "assessment-dialog": "/attempts/attempt",
  "submission-waiting": "/attempts/attempt",
  "submission-released": "/attempts/attempt",
  empty: "/dashboard",
  error: "/dashboard",
  loading: "/dashboard",
};
window.__audit = {
  scenario,
  errors: [],
  warnings: [],
  unhandled: [],
  requests: [],
};
window.addEventListener("error", (e) => window.__audit.errors.push(e.message));
window.addEventListener("unhandledrejection", (e) =>
  window.__audit.errors.push(String(e.reason)),
);
const log = console.error.bind(console);
console.error = (...a) => {
  window.__audit.errors.push(a.map(String).join(" "));
  log(...a);
};
const warn = console.warn.bind(console);
console.warn = (...a) => {
  window.__audit.warnings.push(a.map(String).join(" "));
  warn(...a);
};
const originalFetch = window.fetch.bind(window);
window.fetch = async (input, options = {}) => {
  const url = new URL(
    typeof input === "string" ? input : input.url,
    location.origin,
  );
  if (!url.pathname.startsWith("/api/v1/"))
    return originalFetch(input, options);
  const path = url.pathname.slice(7);
  window.__audit.requests.push(path);
  const reply = (data, status = 200) =>
    Promise.resolve(
      new Response(JSON.stringify(data), {
        status,
        headers: { "Content-Type": "application/json" },
      }),
    );
  if (scenario === "new-teacher-dashboard") {
    if (
      ["/academics/classes", "/academics/subjects", "/quizzes"].includes(path)
    )
      return reply([]);
    if (path === "/academics/context")
      return reply({ assignments: [], enrollments: [] });
  }
  if (path === "/auth/me")
    return scenario === "login" || scenario.startsWith("registration")
      ? reply({ detail: "Please sign in." }, 401)
      : reply(user);
  if (scenario === "loading" && path === "/quizzes")
    return new Promise(() => {});
  if (scenario === "error" && path === "/quizzes")
    return reply(
      {
        detail:
          "The request could not be completed. Please check your connection and try again. " +
          long,
      },
      503,
    );
  if (
    path === "/auth/classes" ||
    path === "/academics/classes" ||
    path === "/auth/registration-options"
  )
    return reply(classes);
  const emptyWorkspace = scenario === "new-teacher-dashboard";
  if (path === "/academics/management") {
    const resources = {
      years: [
        {
          id: "year",
          name: "2026–2027 — Fictional academic workspace",
          starts_on: "2026-09-01",
          ends_on: "2027-06-30",
          is_active: true,
          can_edit: true,
        },
      ],
      semesters: [
        {
          id: "semester",
          name: "First semester — Fictional workspace",
          academic_year_id: "year",
          starts_on: "2026-09-01",
          ends_on: "2027-01-31",
          is_active: true,
          can_edit: true,
        },
      ],
      classes: classes.map((c) => ({ ...c, is_active: true, can_edit: true })),
      subjects: subjects.map((c) => ({
        ...c,
        description: long,
        is_active: true,
        can_edit: true,
      })),
      assignments: assignments.map((c) => ({
        ...c,
        is_active: true,
        can_edit: true,
        teacher_id: "user",
      })),
    };
    return reply({
      ...Object.fromEntries(
        Object.entries(resources).map(([key, value]) => [
          key,
          emptyWorkspace ? [] : value,
        ]),
      ),
      counts: {
        years: emptyWorkspace ? 0 : 1,
        semesters: emptyWorkspace ? 0 : 1,
        classes: emptyWorkspace ? 0 : 2,
        subjects: emptyWorkspace ? 0 : 1,
        assignments: emptyWorkspace ? 0 : 1,
        chapters: emptyWorkspace ? 0 : 1,
        topics: emptyWorkspace ? 0 : 1,
        quizzes: emptyWorkspace ? 0 : 8,
      },
      setup: Object.fromEntries(
        [
          "years",
          "semesters",
          "classes",
          "subjects",
          "assignments",
          "curriculum",
          "quiz",
        ].map((key) => [key, !emptyWorkspace]),
      ),
    });
  }
  if (path === "/academics/students")
    return reply({ items: enrollments, has_more: false });
  if (path === "/academics/subjects")
    return reply(emptyWorkspace ? [] : subjects);
  if (path === "/academics/context")
    return reply({
      assignments,
      enrollments: student
        ? [{ id: "enroll", status: "approved", class_id: "class" }]
        : [],
    });
  if (path === "/academics/enrollments") return reply(enrollments);
  if (path === "/curriculum")
    return reply({
      chapters,
      progress: [
        { chapter_id: "chapter", topic_id: null, is_completed: true },
        { chapter_id: "chapter", topic_id: "topic", is_completed: true },
      ],
    });
  if (path === "/quizzes" || path === "/student/quizzes")
    return reply(
      scenario === "empty" || emptyWorkspace
        ? []
        : Array.from({ length: 8 }, (_, i) => ({ ...quiz, id: "quiz" + i })),
    );
  if (path === "/quizzes/quiz") return reply(quiz);
  if (path === "/ai/quizzes/quiz/jobs")
    return reply(
      scenario.startsWith("generation")
        ? [
            {
              id: "job",
              status: scenario === "generation" ? "running" : "failed",
              retry_count: 2,
              completed_questions: 1,
              requested_questions: 3,
              last_batch_error: "ollama_timeout",
            },
          ]
        : [],
    );
  if (path === "/quizzes/quiz/monitor")
    return reply({
      eligible: 12,
      not_started: 4,
      attempts: enrollments.map((e) => ({
        id: e.id,
        student: name,
        status: "in_progress",
      })),
    });
  if (path === "/quizzes/quiz/report")
    return reply({
      status: "released",
      participants: 12,
      absent: 0,
      completion_rate: "100",
      average_accuracy: "66.67",
      rankings: results.map((r) => ({ ...r, student_id: r.id })),
    });
  if (path === "/results/summary")
    return reply({
      assessments: 12,
      earned_points: "80.04",
      max_points: "120.00",
    });
  if (path === "/results") return reply(results);
  if (path === "/attempts/attempt")
    return reply({
      id: "attempt",
      quiz_id: "quiz",
      title: quiz.title,
      status: scenario.startsWith("submission") ? "submitted" : "in_progress",
      server_now: date(0),
      deadline_at: date(3600000),
      release_at: date(3600000),
      questions,
      answers: [],
    });
  if (path === "/attempts/attempt/result")
    return reply(
      scenario === "submission-released"
        ? {
            status: "released",
            earned_points: "6.67",
            max_points: "10.00",
            accuracy: "66.67",
          }
        : { status: "locked" },
    );
  window.__audit.unhandled.push(path);
  return reply({ detail: "Unmapped audit fixture" }, 404);
};
history.replaceState({}, "", paths[scenario] || "/dashboard");
