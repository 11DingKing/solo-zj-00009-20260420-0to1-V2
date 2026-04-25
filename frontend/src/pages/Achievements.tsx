import React, { useState, useEffect } from 'react'
import { Trophy, Lock, Unlock, Star, Flame, Target, Award, Medal, Zap, Crown, Gem, Sparkles } from 'lucide-react'
import dayjs from 'dayjs'
import { achievementsApi } from '@/services/api'
import { Achievement, ACHIEVEMENT_ICONS } from '@/types'

const iconMap: Record<string, React.FC<{ className?: string }>> = {
  first_step: Star,
  week_streak: Flame,
  half_month: Zap,
  month_warrior: Trophy,
  hundred_records: Target,
  thousand_records: Award,
  beginner: Medal,
  expert: Crown,
  master: Gem,
  legend: Sparkles,
  first_goal: Target,
  goal_master: Trophy,
  goal_legend: Crown,
}

const Achievements: React.FC = () => {
  const [achievements, setAchievements] = useState<Achievement[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState<'all' | 'unlocked' | 'locked'>('all')

  useEffect(() => {
    fetchAchievements()
  }, [])

  const fetchAchievements = async () => {
    try {
      setLoading(true)
      const response = await achievementsApi.getAll()
      setAchievements(response.data)
    } catch (error) {
      console.error('Failed to fetch achievements:', error)
    } finally {
      setLoading(false)
    }
  }

  const filteredAchievements = achievements.filter((a) => {
    if (filter === 'unlocked') return a.is_unlocked
    if (filter === 'locked') return !a.is_unlocked
    return true
  })

  const unlockedCount = achievements.filter((a) => a.is_unlocked).length
  const totalCount = achievements.length

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-gray-500">加载中...</div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">成就墙</h1>
        <p className="text-gray-500 mt-1">收集成就，见证您的运动旅程</p>
      </div>

      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-3">
            <div className="p-3 bg-yellow-100 rounded-xl">
              <Trophy className="w-8 h-8 text-yellow-600" />
            </div>
            <div>
              <p className="text-sm text-gray-500">已解锁成就</p>
              <p className="text-2xl font-bold text-gray-900">
                {unlockedCount}
                <span className="text-sm font-normal text-gray-500 ml-1">/ {totalCount}</span>
              </p>
            </div>
          </div>
          <div className="text-right">
            <p className="text-sm text-gray-500">完成度</p>
            <p className="text-2xl font-bold text-primary-600">
              {totalCount > 0 ? ((unlockedCount / totalCount) * 100).toFixed(1) : 0}%
            </p>
          </div>
        </div>
        <div className="w-full bg-gray-200 rounded-full h-3">
          <div
            className="h-3 rounded-full bg-gradient-to-r from-yellow-400 to-orange-500 transition-all duration-500"
            style={{ width: `${totalCount > 0 ? (unlockedCount / totalCount) * 100 : 0}%` }}
          />
        </div>
      </div>

      <div className="flex gap-2 overflow-x-auto pb-2">
        {[
          { value: 'all' as const, label: '全部' },
          { value: 'unlocked' as const, label: '已解锁' },
          { value: 'locked' as const, label: '未解锁' },
        ].map((f) => (
          <button
            key={f.value}
            onClick={() => setFilter(f.value)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors whitespace-nowrap ${
              filter === f.value
                ? 'bg-primary-500 text-white'
                : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {filteredAchievements.length === 0 ? (
        <div className="card text-center py-12">
          <Lock className="w-16 h-16 text-gray-300 mx-auto mb-4" />
          <p className="text-gray-500">
            {filter === 'unlocked' ? '暂无已解锁的成就' : '暂无可显示的成就'}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
          {filteredAchievements.map((achievement) => {
            const iconConfig = ACHIEVEMENT_ICONS[achievement.icon_key] || {
              color: 'text-gray-600',
              bgColor: 'bg-gray-100',
            }
            const Icon = iconMap[achievement.icon_key] || Trophy

            return (
              <div
                key={achievement.id}
                className={`card relative overflow-hidden transition-all duration-300 ${
                  achievement.is_unlocked
                    ? 'hover:shadow-lg hover:-translate-y-1'
                    : 'opacity-60 grayscale'
                }`}
              >
                {achievement.is_unlocked && (
                  <div className="absolute top-2 right-2">
                    <Unlock className="w-4 h-4 text-green-500" />
                  </div>
                )}
                {!achievement.is_unlocked && (
                  <div className="absolute top-2 right-2">
                    <Lock className="w-4 h-4 text-gray-400" />
                  </div>
                )}

                <div className="flex flex-col items-center text-center py-4">
                  <div
                    className={`p-4 rounded-2xl mb-3 ${
                      achievement.is_unlocked ? iconConfig.bgColor : 'bg-gray-100'
                    }`}
                  >
                    <Icon
                      className={`w-10 h-10 ${
                        achievement.is_unlocked ? iconConfig.color : 'text-gray-400'
                      }`}
                    />
                  </div>

                  <h4 className="font-semibold text-gray-900 mb-1">
                    {achievement.name}
                  </h4>
                  <p className="text-sm text-gray-500 mb-3">
                    {achievement.description}
                  </p>

                  {achievement.is_unlocked && achievement.unlocked_at && (
                    <div className="flex items-center gap-1 text-xs text-green-600">
                      <Star className="w-3 h-3" />
                      <span>
                        解锁于 {dayjs(achievement.unlocked_at).format('YYYY-MM-DD')}
                      </span>
                    </div>
                  )}

                  {!achievement.is_unlocked && (
                    <div className="text-xs text-gray-400">
                      {achievement.requirement_value > 0 && (
                        <span>
                          需要: {achievement.requirement_value}
                          {achievement.achievement_type === 'total_duration' && ' 分钟'}
                          {achievement.achievement_type === 'consecutive_days' && ' 天'}
                          {achievement.achievement_type === 'total_records' && ' 次记录'}
                          {achievement.achievement_type === 'completed_goals' && ' 个目标'}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

export default Achievements
