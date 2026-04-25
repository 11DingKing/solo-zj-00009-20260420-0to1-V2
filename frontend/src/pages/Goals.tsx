import React, { useState, useEffect } from 'react'
import { Plus, Trash2, Target, Calendar, Clock, Flame, CheckCircle, XCircle, AlertCircle } from 'lucide-react'
import dayjs from 'dayjs'
import { goalsApi } from '@/services/api'
import { Goal, GoalCreate, GOAL_TYPE_LABELS, GOAL_STATUS_LABELS, GoalType } from '@/types'

const Goals: React.FC = () => {
  const [goals, setGoals] = useState<Goal[]>([])
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [filterStatus, setFilterStatus] = useState<string>('all')
  const [formData, setFormData] = useState<GoalCreate>({
    goal_type: 'weekly_count',
    target_value: 3,
    start_date: dayjs().format('YYYY-MM-DD'),
    end_date: dayjs().add(7, 'day').format('YYYY-MM-DD'),
  })
  const [formError, setFormError] = useState('')

  useEffect(() => {
    fetchGoals()
  }, [filterStatus])

  const fetchGoals = async () => {
    try {
      setLoading(true)
      const params = filterStatus !== 'all' ? { status: filterStatus } : undefined
      const response = await goalsApi.getAll(params)
      setGoals(response.data)
    } catch (error) {
      console.error('Failed to fetch goals:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setFormError('')

    if (formData.target_value <= 0) {
      setFormError('目标值必须大于0')
      return
    }

    if (dayjs(formData.start_date).isAfter(formData.end_date)) {
      setFormError('开始日期必须早于截止日期')
      return
    }

    try {
      await goalsApi.create(formData)
      setShowForm(false)
      setFormData({
        goal_type: 'weekly_count',
        target_value: 3,
        start_date: dayjs().format('YYYY-MM-DD'),
        end_date: dayjs().add(7, 'day').format('YYYY-MM-DD'),
      })
      fetchGoals()
    } catch (error: any) {
      setFormError(error.response?.data?.detail || '创建目标失败')
    }
  }

  const handleDelete = async (goalId: number) => {
    if (!window.confirm('确定要删除这个目标吗？')) {
      return
    }
    try {
      await goalsApi.delete(goalId)
      fetchGoals()
    } catch (error) {
      console.error('Failed to delete goal:', error)
    }
  }

  const getProgressPercentage = (goal: Goal) => {
    if (goal.target_value === 0) return 0
    return Math.min(100, (goal.current_progress / goal.target_value) * 100)
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="w-5 h-5 text-green-600" />
      case 'expired':
        return <XCircle className="w-5 h-5 text-gray-500" />
      default:
        return <AlertCircle className="w-5 h-5 text-blue-600" />
    }
  }

  const getTypeIcon = (type: GoalType) => {
    switch (type) {
      case 'weekly_count':
        return <Target className="w-5 h-5" />
      case 'monthly_duration':
        return <Clock className="w-5 h-5" />
      case 'consecutive_days':
        return <Flame className="w-5 h-5" />
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-gray-500">加载中...</div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">我的目标</h1>
          <p className="text-gray-500 mt-1">设置运动目标，追踪您的进步</p>
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className="flex items-center gap-2 px-4 py-2 bg-primary-500 text-white rounded-lg hover:bg-primary-600 transition-colors"
        >
          <Plus className="w-5 h-5" />
          新建目标
        </button>
      </div>

      {showForm && (
        <div className="card">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">创建新目标</h3>
          <form onSubmit={handleSubmit} className="space-y-4">
            {formError && (
              <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-red-600 text-sm">
                {formError}
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  目标类型
                </label>
                <select
                  value={formData.goal_type}
                  onChange={(e) => setFormData({ ...formData, goal_type: e.target.value as GoalType })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                >
                  <option value="weekly_count">周运动次数</option>
                  <option value="monthly_duration">月总时长（分钟）</option>
                  <option value="consecutive_days">连续打卡天数</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  目标值
                </label>
                <input
                  type="number"
                  min="1"
                  value={formData.target_value}
                  onChange={(e) => setFormData({ ...formData, target_value: parseInt(e.target.value) || 1 })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  开始日期
                </label>
                <input
                  type="date"
                  value={formData.start_date}
                  onChange={(e) => setFormData({ ...formData, start_date: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  截止日期
                </label>
                <input
                  type="date"
                  value={formData.end_date}
                  onChange={(e) => setFormData({ ...formData, end_date: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                />
              </div>
            </div>

            <div className="flex justify-end gap-3 pt-4">
              <button
                type="button"
                onClick={() => setShowForm(false)}
                className="px-4 py-2 text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
              >
                取消
              </button>
              <button
                type="submit"
                className="px-4 py-2 bg-primary-500 text-white rounded-lg hover:bg-primary-600 transition-colors"
              >
                创建目标
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="flex gap-2 overflow-x-auto pb-2">
        {[
          { value: 'all', label: '全部' },
          { value: 'in_progress', label: '进行中' },
          { value: 'completed', label: '已完成' },
          { value: 'expired', label: '已过期' },
        ].map((filter) => (
          <button
            key={filter.value}
            onClick={() => setFilterStatus(filter.value)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors whitespace-nowrap ${
              filterStatus === filter.value
                ? 'bg-primary-500 text-white'
                : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
            }`}
          >
            {filter.label}
          </button>
        ))}
      </div>

      {goals.length === 0 ? (
        <div className="card text-center py-12">
          <Target className="w-16 h-16 text-gray-300 mx-auto mb-4" />
          <p className="text-gray-500">暂无目标</p>
          <p className="text-gray-400 text-sm mt-1">点击"新建目标"来创建您的第一个运动目标</p>
        </div>
      ) : (
        <div className="grid gap-4">
          {goals.map((goal) => {
            const progress = getProgressPercentage(goal)
            const typeLabel = GOAL_TYPE_LABELS[goal.goal_type]
            const statusLabel = GOAL_STATUS_LABELS[goal.status]

            return (
              <div key={goal.id} className="card">
                <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-3 mb-2">
                      <div className={`p-2 rounded-lg ${statusLabel.color}`}>
                        {getTypeIcon(goal.goal_type)}
                      </div>
                      <div>
                        <h4 className="font-semibold text-gray-900">
                          {typeLabel.label}
                        </h4>
                        <div className="flex items-center gap-2 mt-1">
                          {getStatusIcon(goal.status)}
                          <span className={`text-sm px-2 py-0.5 rounded ${statusLabel.color}`}>
                            {statusLabel.label}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 text-sm text-gray-500 mb-4">
                      <Calendar className="w-4 h-4" />
                      <span>
                        {dayjs(goal.start_date).format('YYYY-MM-DD')} ~ {dayjs(goal.end_date).format('YYYY-MM-DD')}
                      </span>
                    </div>

                    <div className="space-y-2">
                      <div className="flex justify-between text-sm">
                        <span className="text-gray-600">
                          进度: {goal.current_progress} / {goal.target_value} {typeLabel.unit}
                        </span>
                        <span className="font-medium text-gray-900">
                          {progress.toFixed(1)}%
                        </span>
                      </div>
                      <div className="w-full bg-gray-200 rounded-full h-3">
                        <div
                          className={`h-3 rounded-full transition-all duration-300 ${
                            goal.status === 'completed'
                              ? 'bg-green-500'
                              : goal.status === 'expired'
                              ? 'bg-gray-400'
                              : 'bg-primary-500'
                          }`}
                          style={{ width: `${progress}%` }}
                        />
                      </div>
                    </div>
                  </div>

                  {goal.status !== 'completed' && (
                    <button
                      onClick={() => handleDelete(goal.id)}
                      className="p-2 text-gray-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition-colors"
                      title="删除目标"
                    >
                      <Trash2 className="w-5 h-5" />
                    </button>
                  )}
                </div>

                {goal.completed_at && (
                  <div className="mt-4 pt-4 border-t border-gray-100">
                    <p className="text-sm text-green-600">
                      <CheckCircle className="w-4 h-4 inline mr-1" />
                      于 {dayjs(goal.completed_at).format('YYYY-MM-DD HH:mm')} 完成
                    </p>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

export default Goals
