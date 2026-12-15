// Shared types mirroring the backend /api/v1 schemas.

export type Role = "teacher" | "student";

export interface User {
  id: number;
  name: string;
  email: string;
  role: Role;
  initials: string;
  streak_days: number;
}

export interface AvatarConfig {
  avatar_name: string;
  voice_persona: string;
}

export interface Course {
  id: number;
  name: string;
  join_code: string;
  status: "draft" | "published";
  avatar: AvatarConfig;
  chapter_count: number;
  enrolled: number;
  avg_score: number;
  ai_questions: number;
}

export interface Chapter {
  id: number;
  title: string;
  order_index: number;
  script_status: "pending" | "processing" | "approved";
  slide_count: number;
  material_count: number;
  has_quiz: boolean;
  completion?: number;
}

export interface CourseDetail extends Course {
  chapters: Chapter[];
}

export interface Slide {
  id: number;
  order_index: number;
  kicker: string;
  title: string;
  bullets: string[];
  script: string;
  takeaways: string[];
  html: string;
}

export interface Material {
  id: number;
  file_name: string;
  file_type: "pdf" | "doc" | "ppt";
  size_bytes: number;
  embed_status: string;
  uploaded_at: string;
}

export interface Job {
  id: number;
  chapter_id: number;
  type: string;
  status: "queued" | "processing" | "done" | "failed";
  progress: number;
  stage_label: string;
  error: string | null;
}

export interface EnrolledCourse {
  course_id: number;
  name: string;
  join_code: string;
  chapter_count: number;
  completion: number;
  time_spent_label: string;
  current: boolean;
  last_chapter_id: number | null;
}

export interface QuizQuestion {
  id: number;
  order_index: number;
  type: "mc" | "text" | "file";
  text: string;
  options: string[];
}

export interface Quiz {
  id: number;
  title: string;
  questions: QuizQuestion[];
}

export interface QuizQuestionFull extends QuizQuestion {
  correct_index: number | null;
}

export interface QuizFull {
  id: number;
  title: string;
  questions: QuizQuestionFull[];
}

export type AttemptStatus = "pending_review" | "graded";

export interface QuizResult {
  attempt_id: number;
  status: AttemptStatus;
  /** null until every answer is graded (BR11) */
  score: number | null;
  total: number;
  correct: number;
  pending_review: number;
  per_question: Array<{
    id: number;
    type: string;
    correct?: boolean;
    chosen?: number;
    correct_index?: number;
    pending?: boolean;
    awarded?: number | null;
    answer?: string | number | null;
    feedback?: string;
  }>;
}

export interface UploadedAnswer {
  key: string;
  file_name: string;
}

export interface PendingAttempt {
  attempt_id: number;
  student_name: string;
  course_name: string;
  chapter_title: string;
  quiz_title: string;
  submitted_at: string;
  pending: number;
}

export interface AnswerReview {
  question_id: number;
  type: "mc" | "text" | "file";
  text: string;
  options: string[];
  correct_index: number | null;
  response: string | number | null;
  file_name: string | null;
  awarded: number | null;
  auto_graded: boolean;
  feedback: string;
}

export interface AttemptReview {
  attempt_id: number;
  status: AttemptStatus;
  score: number | null;
  student_name: string;
  quiz_title: string;
  chapter_id: number;
  submitted_at: string;
  answers: AnswerReview[];
}

export interface StudentStat {
  name: string;
  state: "active" | "missed" | "finished";
  score: number;
  questions: number;
  completion: number;
}

export interface CourseAnalytics {
  course_id: number;
  name: string;
  enrolled: number;
  avg_score: number;
  ai_questions: number;
  engagement: { active: number; missed: number; finished: number };
  students: StudentStat[];
  chapters: Array<{ id: number; title: string; order_index: number }>;
}

export interface Heatmap {
  slides: string[];
  replay: number[];
  question: number[];
}

export interface ChapterContent {
  id: number;
  title: string;
  course_id: number;
  course_name: string;
  avatar: AvatarConfig;
  slides: Slide[];
  materials: Material[];
  has_quiz: boolean;
  last_slide_index: number;
  completion: number;
}

export interface DashboardData {
  chapters_completed: number;
  chapters_total: number;
  streak_days: number;
  courses: Array<{
    course_id: number;
    name: string;
    completion: number;
    time_spent_label: string;
  }>;
  quiz_history: Array<{
    course: string;
    chapter: string;
    quiz: string;
    chapter_id: number;
    score: number | null;
    date: string;
    state: "done" | "pending" | "missed";
  }>;
}

export interface NotificationItem {
  id: number;
  message: string;
  link_route: string | null;
  read: boolean;
  created_at: string;
}
