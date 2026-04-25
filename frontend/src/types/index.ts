export interface User {
  id: number
  username: string
  email: string
  created_at: string
}

export interface Exercise {
  id: number
  name: string
  category: string
  unit: string
  is_system: boolean
  user_id: number | null
}

export interface PlanDayExercise {
  id: number
  exercise_id: number
  target_sets: number | null
  target_reps: number | null
  target_km: number | null
  target_minutes: number | null
  exercise?: Exercise
}

export interface PlanDay {
  id: number
  day_of_week: number
  exercises: PlanDayExercise[]
}

export interface WeeklyPlan {
  id: number
  name: string
  description: string | null
  is_active: boolean
  user_id: number
  plan_days: PlanDay[]
  created_at: string
  updated_at: string
}

export interface TrainingRecord {
  id: number
  user_id: number
  exercise_id: number
  plan_day_exercise_id: number | null
  actual_sets: number | null
  actual_reps: number | null
  actual_km: number | null
  actual_minutes: number | null
  weight: number | null
  duration_minutes: number | null
  notes: string | null
  recorded_at: string
  created_at: string
  exercise?: Exercise
}

export interface WeeklyStats {
  training_days: number
  total_records: number
}

export interface MonthlyStats {
  total_duration_minutes: number
  training_days: number
}

export interface DailyFrequencyItem {
  date: string
  has_training: boolean
}

export interface DailyFrequencyResponse {
  data: DailyFrequencyItem[]
}

export interface CategoryDurationItem {
  category: string
  category_name: string
  duration_minutes: number
  percentage: number
}

export interface CategoryDurationResponse {
  data: CategoryDurationItem[]
  total_duration: number
}

export interface DashboardStats {
  weekly_training_days: number
  monthly_total_duration: number
  daily_frequency: DailyFrequencyResponse
  category_duration: CategoryDurationResponse
}

export const CATEGORIES: Record<string, { label: string; color: string }> = {
  cardio: { label: '有氧', color: 'bg-blue-100 text-blue-800' },
  strength: { label: '力量', color: 'bg-red-100 text-red-800' },
  flexibility: { label: '柔韧', color: 'bg-green-100 text-green-800' },
}

export const UNITS: Record<string, string> = {
  km: '公里',
  reps: '次',
  sets_reps: '组×次',
  minutes: '分钟',
}

export const DAYS_OF_WEEK = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

export type GoalType = 'weekly_count' | 'monthly_duration' | 'consecutive_days'
export type GoalStatus = 'in_progress' | 'completed' | 'expired'

export interface Goal {
  id: number
  user_id: number
  goal_type: GoalType
  target_value: number
  current_progress: number
  start_date: string
  end_date: string
  status: GoalStatus
  completed_at: string | null
  created_at: string
  updated_at: string
}

export interface GoalCreate {
  goal_type: GoalType
  target_value: number
  start_date: string
  end_date: string
}

export interface GoalProgressItem {
  goal_id: number
  goal_type: GoalType
  target_value: number
  current_progress: number
  progress_percentage: number
}

export interface WeeklyGoalProgress {
  in_progress_goals: GoalProgressItem[]
  total_progress_percentage: number
}

export type AchievementType = 'consecutive_days' | 'total_duration' | 'completed_goals' | 'total_records'

export interface Achievement {
  id: number
  name: string
  description: string
  achievement_type: AchievementType
  requirement_value: number
  icon_key: string
  created_at: string
  is_unlocked: boolean
  unlocked_at: string | null
}

export const GOAL_TYPE_LABELS: Record<GoalType, { label: string; unit: string }> = {
  weekly_count: { label: '周运动次数', unit: '次' },
  monthly_duration: { label: '月总时长', unit: '分钟' },
  consecutive_days: { label: '连续打卡天数', unit: '天' },
}

export const GOAL_STATUS_LABELS: Record<GoalStatus, { label: string; color: string }> = {
  in_progress: { label: '进行中', color: 'bg-blue-100 text-blue-800' },
  completed: { label: '已完成', color: 'bg-green-100 text-green-800' },
  expired: { label: '已过期', color: 'bg-gray-100 text-gray-800' },
}

export const ACHIEVEMENT_ICONS: Record<string, { color: string; bgColor: string }> = {
  first_step: { color: 'text-yellow-600', bgColor: 'bg-yellow-100' },
  week_streak: { color: 'text-blue-600', bgColor: 'bg-blue-100' },
  half_month: { color: 'text-indigo-600', bgColor: 'bg-indigo-100' },
  month_warrior: { color: 'text-purple-600', bgColor: 'bg-purple-100' },
  hundred_records: { color: 'text-green-600', bgColor: 'bg-green-100' },
  thousand_records: { color: 'text-emerald-600', bgColor: 'bg-emerald-100' },
  beginner: { color: 'text-orange-600', bgColor: 'bg-orange-100' },
  expert: { color: 'text-red-600', bgColor: 'bg-red-100' },
  master: { color: 'text-pink-600', bgColor: 'bg-pink-100' },
  legend: { color: 'text-amber-600', bgColor: 'bg-amber-100' },
  first_goal: { color: 'text-teal-600', bgColor: 'bg-teal-100' },
  goal_master: { color: 'text-cyan-600', bgColor: 'bg-cyan-100' },
  goal_legend: { color: 'text-sky-600', bgColor: 'bg-sky-100' },
}
