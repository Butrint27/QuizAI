import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAuth } from "../auth/context";
import { useCatalog } from "../academics/hooks";
import type { Curriculum } from "../curriculum/types";
import type { Scale } from "./types";
import { CurriculumSelection } from "./CurriculumSelection";
import {
  Input,
  Select,
  Textarea,
  Button,
  PageHeader,
  Card,
  Loading,
  Empty,
  ErrorState,
} from "../../components/ui";
const schema = z.object({
  title: z.string().trim().min(1).max(255),
  description: z.string().max(4000),
  assessment_type: z.enum(["practice", "quiz", "test", "midterm", "final"]),
  difficulty: z.enum(["easy", "medium", "hard", "mixed"]),
  question_count: z.number().int().min(1).max(30),
  max_points: z.number().positive().max(10000),
  duration_minutes: z.number().int().min(1).max(1440),
  grading_scale_id: z.string(),
});
type Values = z.infer<typeof schema>;
export function CreateAssessment() {
  const { user } = useAuth();
  const catalog = useCatalog();
  const navigate = useNavigate();
  const [year, setYear] = useState("");
  const [semester, setSemester] = useState("");
  const [classroom, setClassroom] = useState("");
  const [subject, setSubject] = useState("");
  const [chapters, setChapters] = useState<string[]>([]);
  const [topics, setTopics] = useState<string[]>([]);
  const own =
    catalog.data?.assignments.filter(
      (a) =>
        a.teacher_id === user?.id && a.status === "approved" && a.is_active,
    ) ?? [];
  const y = year || own[0]?.academic_year_id;
  const sy = own.filter((a) => a.academic_year_id === y);
  const sem = semester || sy[0]?.semester_id;
  const ss = sy.filter((a) => a.semester_id === sem);
  const cl = classroom || ss[0]?.classroom_id;
  const sc = ss.filter((a) => a.classroom_id === cl);
  const su = subject || sc[0]?.subject_id;
  const assignment = sc.find((a) => a.subject_id === su);
  const curriculum = useQuery({
    queryKey: ["curriculum", user?.id, assignment?.id],
    queryFn: () => api<Curriculum>(`/curriculum/${assignment!.id}`),
    enabled: !!assignment,
  });
  const eligible = useQuery({
    queryKey: ["eligible", user?.id, assignment?.id],
    queryFn: () =>
      api<{ eligible_count: number }>(
        `/quizzes/eligibility?classroom_id=${cl}&subject_id=${su}&semester_id=${sem}`,
      ),
    enabled: !!assignment,
  });
  const scales = useQuery({
    queryKey: ["scales", user?.id],
    queryFn: () => api<Scale[]>("/grading/scales"),
  });
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      title: "",
      description: "",
      assessment_type: "quiz",
      difficulty: "mixed",
      question_count: 10,
      max_points: 10,
      duration_minutes: 20,
      grading_scale_id: "",
    },
  });
  const create = useMutation({
    mutationFn: (values: Values) =>
      api<{ id: string }>("/quizzes", "POST", {
        ...values,
        grading_scale_id:
          values.grading_scale_id || scales.data?.find((s) => s.is_active)?.id,
        max_points: String(values.max_points),
        classroom_id: cl,
        subject_id: su,
        semester_id: sem,
        chapter_ids: chapters,
        topic_ids: topics,
      }),
    onSuccess: (q) => navigate(`/quizzes/${q.id}`),
  });
  const resetScope = () => {
    setChapters([]);
    setTopics([]);
  };
  if (catalog.isLoading) return <Loading />;
  if (!catalog.data)
    return <ErrorState error={catalog.error} retry={() => catalog.refetch()} />;
  if (!own.length)
    return (
      <Empty>
        No approved teaching assignment yet.{" "}
        <Link to="/subjects">Create or request one</Link> before creating an
        assessment.
      </Empty>
    );
  return (
    <>
      <PageHeader
        title="Create assessment"
        description="Choose your classroom, covered curriculum and configuration. Questions are reviewed before publication."
      />
      <ErrorState
        error={
          catalog.error ||
          curriculum.error ||
          eligible.error ||
          scales.error ||
          create.error
        }
      />
      <form
        className="stack"
        onSubmit={form.handleSubmit((values) => {
          if (assignment && (chapters.length || topics.length))
            create.mutate(values);
        })}
      >
        <Card>
          <h2>1. Academic information</h2>
          <div className="fields">
            <Select
              label="Academic year"
              value={y}
              onChange={(e) => {
                setYear(e.target.value);
                setSemester("");
                setClassroom("");
                setSubject("");
                resetScope();
              }}
            >
              {catalog.data.years
                .filter((y) => own.some((a) => a.academic_year_id === y.id))
                .map((y) => (
                  <option value={y.id} key={y.id}>
                    {y.name}
                  </option>
                ))}
            </Select>
            <Select
              label="Semester"
              value={sem}
              onChange={(e) => {
                setSemester(e.target.value);
                setClassroom("");
                setSubject("");
                resetScope();
              }}
            >
              {catalog.data.semesters
                .filter((s) => sy.some((a) => a.semester_id === s.id))
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    Semester {s.number}
                  </option>
                ))}
            </Select>
            <Select
              label="Classroom"
              value={cl}
              onChange={(e) => {
                setClassroom(e.target.value);
                setSubject("");
                resetScope();
              }}
            >
              {catalog.data.classrooms
                .filter((c) => ss.some((a) => a.classroom_id === c.id))
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} · Grade {c.grade_level}
                  </option>
                ))}
            </Select>
            <Select
              label="Subject"
              value={su}
              onChange={(e) => {
                setSubject(e.target.value);
                resetScope();
              }}
            >
              {catalog.data.subjects
                .filter((s) => sc.some((a) => a.subject_id === s.id))
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
            </Select>
            <Select
              label="Assessment type"
              {...form.register("assessment_type")}
            >
              <option value="practice">
                Practice quiz (no academic credit)
              </option>
              <option value="quiz">Quiz</option>
              <option value="test">Test</option>
              <option value="midterm">Midterm</option>
              <option value="final">Final exam</option>
            </Select>
          </div>
          <p className="notice">
            {eligible.data
              ? `${eligible.data.eligible_count} approved eligible students`
              : "Checking eligibility…"}{" "}
            · Published sessions are distributed automatically to the classroom.
            No individual student selection.
          </p>
        </Card>
        <Card>
          <h2>2. Covered curriculum</h2>
          {curriculum.isLoading ? (
            <Loading />
          ) : curriculum.data ? (
            <CurriculumSelection
              data={curriculum.data}
              chapters={chapters}
              topics={topics}
              onChapters={setChapters}
              onTopics={setTopics}
            />
          ) : (
            <p>Choose an authorized subject.</p>
          )}
          {curriculum.data?.chapters.length === 0 && (
            <p>
              <Link to={`/subjects/${assignment?.id}/curriculum`}>
                Add and cover curriculum
              </Link>{" "}
              first.
            </p>
          )}
        </Card>
        <Card>
          <h2>3. Configuration</h2>
          <div className="stack">
            <Input
              label="Assessment title"
              required
              error={form.formState.errors.title?.message}
              {...form.register("title")}
            />
            <Textarea
              label="Description (optional)"
              {...form.register("description")}
            />
            <div className="fields">
              <Input
                label="Number of questions"
                type="number"
                min={1}
                max={30}
                required
                error={form.formState.errors.question_count?.message}
                {...form.register("question_count", { valueAsNumber: true })}
              />
              <Select label="Difficulty" {...form.register("difficulty")}>
                <option value="mixed">Mixed</option>
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </Select>
              <Input
                label="Maximum points"
                type="number"
                min="0.01"
                max={10000}
                step="0.01"
                required
                {...form.register("max_points", { valueAsNumber: true })}
              />
              <Input
                label="Duration (minutes)"
                type="number"
                min={1}
                max={1440}
                required
                {...form.register("duration_minutes", { valueAsNumber: true })}
              />
              <Select
                label="Grading scale"
                {...form.register("grading_scale_id")}
              >
                {scales.data
                  ?.filter((s) => s.is_active)
                  .map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
              </Select>
            </div>
            <p className="muted">
              Individual results are released immediately after submission.
              Question answers may be shared by students who finish early.
            </p>
            <Button
              variant="primary"
              disabled={
                create.isPending ||
                (!chapters.length && !topics.length) ||
                !assignment ||
                curriculum.isError ||
                scales.isError
              }
            >
              Create draft & review questions
            </Button>
          </div>
        </Card>
      </form>
    </>
  );
}
