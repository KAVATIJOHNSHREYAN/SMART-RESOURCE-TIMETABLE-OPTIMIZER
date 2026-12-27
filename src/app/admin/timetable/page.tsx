'use client';

import { useState, useMemo } from 'react';
import { motion } from 'framer-motion';
import {
  Clock,
  MapPin,
  Download,
  Sparkles,
  Loader2,
  CheckCircle2,
  AlertTriangle,
  BarChart3,
  Cpu,
} from 'lucide-react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler,
} from 'chart.js';
import { Line } from 'react-chartjs-2';
import { mockData } from '@/lib/mockData';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

type AlgorithmType = 'hybrid' | 'ga' | 'sa';

interface ScheduleEntry {
  section_id: number;
  subject_id: number;
  time_slot_id: number;
  room_id: number;
  faculty_id: number;
}

interface HistoryPoint {
  generation: number;
  best_fitness: number;
  avg_fitness: number;
  hard_conflicts: number;
  soft_conflicts: number;
}

interface EngineMetrics {
  fitness: number;
  hard_conflicts: number;
  soft_conflicts: number;
  is_valid: boolean;
  generations_run: number;
  execution_time_ms: number;
}

interface AnalyticsResult {
  room_utilization_percent: number;
  faculty_workload_distribution: {
    average: number;
    max: number;
    min: number;
  };
  suggestions: string[];
}

interface ComparisonItem {
  algorithm: string;
  algorithm_label: string;
  metrics: EngineMetrics;
}

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
const TIMES = ['09:00 AM', '10:00 AM', '11:00 AM', '12:00 PM', '01:00 PM', '02:00 PM', '03:00 PM'];

function getApiBaseUrl(): string {
  const rawApiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
  let apiUrl = rawApiUrl.replace(/\/api\/v1\/?$/, '').replace(/\/$/, '');
  if (!apiUrl.startsWith('http')) {
    apiUrl = `https://${apiUrl}`;
  }
  return apiUrl;
}

export default function TimetablePage() {
  const [filter, setFilter] = useState<'Computer Science' | 'Information Technology' | 'Business Administration'>(
    'Computer Science'
  );
  const [algorithm, setAlgorithm] = useState<AlgorithmType>('hybrid');
  const [generations, setGenerations] = useState<number>(40);
  const [populationSize, setPopulationSize] = useState<number>(50);

  const [loading, setLoading] = useState(false);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState('');

  const [schedule, setSchedule] = useState<ScheduleEntry[]>([]);
  const [metrics, setMetrics] = useState<EngineMetrics | null>(null);
  const [history, setHistory] = useState<HistoryPoint[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsResult | null>(null);
  const [algorithmLabel, setAlgorithmLabel] = useState<string>('');
  const [comparisons, setComparisons] = useState<ComparisonItem[]>([]);
  const [winner, setWinner] = useState<string>('');

  const buildRequestPayload = () => {
    const deptSubjects = mockData.subjects.filter((s) => s.department === filter);
    const activeSubjects = deptSubjects.length > 0 ? deptSubjects : mockData.subjects;

    // Create 18 realistic weekly class requirements across 2 sections
    const requirements: { section_id: number; subject_id: number }[] = [];
    for (let i = 0; i < 18; i++) {
      const subj = activeSubjects[i % activeSubjects.length];
      requirements.push({
        section_id: (i % 2) + 1,
        subject_id: subj.id,
      });
    }

    return {
      requirements,
      time_slots: Array.from({ length: DAYS.length * TIMES.length }, (_, idx) => idx),
      rooms: mockData.classrooms.map((r) => r.id),
      faculty: mockData.faculty.map((f) => f.id),
      generations,
      population_size: populationSize,
      algorithm,
      slots_per_day: TIMES.length,
    };
  };

  const handleRunEngine = async () => {
    setLoading(true);
    setError('');
    try {
      const apiUrl = getApiBaseUrl();
      const response = await fetch(`${apiUrl}/api/v1/engine/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(buildRequestPayload()),
      });

      if (!response.ok) {
        throw new Error(`Engine returned HTTP ${response.status}`);
      }

      const data = await response.json();
      setSchedule(data.schedule || []);
      setMetrics(data.metrics || null);
      setHistory(data.history || []);
      setAnalytics(data.analytics || null);
      setAlgorithmLabel(data.algorithm_label || algorithm.toUpperCase());
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? `Could not reach CI Engine (${err.message}). Make sure the Python backend is running.`
          : 'Failed to run CI Engine.'
      );
    } finally {
      setLoading(false);
    }
  };

  const handleCompareAlgorithms = async () => {
    setComparing(true);
    setError('');
    try {
      const apiUrl = getApiBaseUrl();
      const response = await fetch(`${apiUrl}/api/v1/engine/compare`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(buildRequestPayload()),
      });

      if (!response.ok) {
        throw new Error(`Benchmark returned HTTP ${response.status}`);
      }

      const data = await response.json();
      setComparisons(data.comparisons || []);
      setWinner(data.winner || '');
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? `Could not run benchmark (${err.message}).`
          : 'Failed to benchmark algorithms.'
      );
    } finally {
      setComparing(false);
    }
  };

  const handleExportCsv = () => {
    if (schedule.length === 0) return;
    const header = 'Day,Time,Section,Subject Code,Subject Name,Room,Faculty\n';
    const rows = schedule.map((entry) => {
      const dayIdx = Math.floor(entry.time_slot_id / TIMES.length);
      const timeIdx = entry.time_slot_id % TIMES.length;
      const subject = mockData.subjects.find((s) => s.id === entry.subject_id);
      const room = mockData.classrooms.find((r) => r.id === entry.room_id);
      const faculty = mockData.faculty.find((f) => f.id === entry.faculty_id);
      return [
        DAYS[dayIdx] || `Day ${dayIdx + 1}`,
        TIMES[timeIdx] || `Slot ${timeIdx + 1}`,
        `Section ${entry.section_id}`,
        subject?.code || `SUB-${entry.subject_id}`,
        `"${subject?.name || 'Subject'}"`,
        room?.roomNumber || `Room ${entry.room_id}`,
        `"${faculty?.name || `Faculty ${entry.faculty_id}`}"`,
      ].join(',');
    });
    const blob = new Blob([header + rows.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `srto-timetable-${filter.toLowerCase().replace(/\s+/g, '-')}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const slotLookup = useMemo(() => {
    const map = new Map<number, ScheduleEntry[]>();
    for (const entry of schedule) {
      const list = map.get(entry.time_slot_id) || [];
      list.push(entry);
      map.set(entry.time_slot_id, list);
    }
    return map;
  }, [schedule]);

  const convergenceData = useMemo(() => {
    return {
      labels: history.map((h) => `G${h.generation}`),
      datasets: [
        {
          label: 'Best Fitness',
          data: history.map((h) => h.best_fitness),
          borderColor: 'rgb(124, 58, 237)',
          backgroundColor: 'rgba(124, 58, 237, 0.12)',
          fill: true,
          tension: 0.3,
        },
        {
          label: 'Population / Current Avg',
          data: history.map((h) => h.avg_fitness),
          borderColor: 'rgb(59, 130, 246)',
          backgroundColor: 'rgba(59, 130, 246, 0.05)',
          borderDash: [4, 4],
          tension: 0.3,
        },
      ],
    };
  }, [history]);

  return (
    <div className="space-y-6 w-full max-w-full pb-20 overflow-x-hidden">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Computational Intelligence Timetable Studio</h2>
          <p className="text-muted-foreground text-sm mt-1">
            Generate conflict-free schedules with Hybrid Memetic GA, Genetic Algorithm (DEAP), or Simulated Annealing.
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <button
            onClick={handleExportCsv}
            disabled={schedule.length === 0}
            className="px-4 py-2 rounded-full font-medium text-sm flex items-center justify-center gap-2 bg-muted text-foreground hover:bg-muted/80 disabled:opacity-50"
          >
            <Download className="w-4 h-4" />
            Export CSV
          </button>
          <button
            onClick={handleCompareAlgorithms}
            disabled={comparing || loading}
            className="px-4 py-2 rounded-full font-medium text-sm flex items-center justify-center gap-2 border border-primary/30 text-primary hover:bg-primary/10 disabled:opacity-50"
          >
            {comparing ? <Loader2 className="w-4 h-4 animate-spin" /> : <BarChart3 className="w-4 h-4" />}
            Benchmark All 3
          </button>
          <button
            onClick={handleRunEngine}
            disabled={loading}
            className="btn-gradient px-5 py-2 rounded-full font-medium text-sm flex items-center justify-center gap-2 disabled:opacity-60"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
            Run CI Engine
          </button>
        </div>
      </div>

      {/* Controls Bar */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 bg-card p-4 rounded-2xl border shadow-sm">
        <div className="lg:col-span-5 flex items-center overflow-x-auto whitespace-nowrap gap-2">
          {(['Computer Science', 'Information Technology', 'Business Administration'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setFilter(tab)}
              className={`px-3.5 py-1.5 rounded-full text-xs font-semibold transition-colors ${
                filter === tab
                  ? 'bg-primary text-primary-foreground'
                  : 'bg-muted text-muted-foreground hover:text-foreground'
              }`}
            >
              {tab}
            </button>
          ))}
        </div>

        <div className="lg:col-span-7 flex flex-wrap items-center justify-end gap-4 text-xs">
          <label className="flex items-center gap-2">
            <Cpu className="w-4 h-4 text-primary" />
            <span className="font-medium text-muted-foreground">Algorithm:</span>
            <select
              value={algorithm}
              onChange={(e) => setAlgorithm(e.target.value as AlgorithmType)}
              className="bg-muted border border-border rounded-lg px-2.5 py-1.5 font-medium"
            >
              <option value="hybrid">Hybrid Memetic GA (Recommended)</option>
              <option value="ga">Genetic Algorithm (DEAP)</option>
              <option value="sa">Simulated Annealing</option>
            </select>
          </label>

          <label className="flex items-center gap-2">
            <span className="font-medium text-muted-foreground">Generations: {generations}</span>
            <input
              type="range"
              min={15}
              max={100}
              step={5}
              value={generations}
              onChange={(e) => setGenerations(Number(e.target.value))}
              className="w-20 accent-primary"
            />
          </label>

          <label className="flex items-center gap-2">
            <span className="font-medium text-muted-foreground">Pop: {populationSize}</span>
            <input
              type="range"
              min={20}
              max={100}
              step={10}
              value={populationSize}
              onChange={(e) => setPopulationSize(Number(e.target.value))}
              className="w-20 accent-primary"
            />
          </label>
        </div>
      </div>

      {error && (
        <div className="bg-red-500/10 border border-red-500/20 text-red-600 text-sm p-4 rounded-xl flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          {error}
        </div>
      )}

      {/* Metrics & Convergence Row */}
      {metrics && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-5 grid grid-cols-2 gap-3">
            <div className="bg-card border rounded-2xl p-4">
              <p className="text-xs text-muted-foreground">Fitness Score ({algorithmLabel})</p>
              <p className="text-2xl font-bold mt-1 text-primary">{metrics.fitness} / 1000</p>
              <p className="text-[11px] text-muted-foreground mt-1">
                {metrics.generations_run} steps · {metrics.execution_time_ms} ms
              </p>
            </div>
            <div className="bg-card border rounded-2xl p-4">
              <p className="text-xs text-muted-foreground">Constraint Status</p>
              <div className="flex items-center gap-1.5 mt-1">
                {metrics.is_valid ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-500" />
                ) : (
                  <AlertTriangle className="w-5 h-5 text-amber-500" />
                )}
                <span className="text-lg font-bold">
                  {metrics.hard_conflicts} Hard / {metrics.soft_conflicts} Soft
                </span>
              </div>
              <p className="text-[11px] text-muted-foreground mt-1">
                {metrics.is_valid ? 'Conflict-free schedule' : 'Hard clashes detected'}
              </p>
            </div>
            {analytics && (
              <>
                <div className="bg-card border rounded-2xl p-4">
                  <p className="text-xs text-muted-foreground">Room Utilization</p>
                  <p className="text-2xl font-bold mt-1">{analytics.room_utilization_percent}%</p>
                </div>
                <div className="bg-card border rounded-2xl p-4">
                  <p className="text-xs text-muted-foreground">Avg Faculty Load</p>
                  <p className="text-2xl font-bold mt-1">
                    {analytics.faculty_workload_distribution.average} hrs
                  </p>
                  <p className="text-[11px] text-muted-foreground mt-1">
                    Min {analytics.faculty_workload_distribution.min} · Max {analytics.faculty_workload_distribution.max}
                  </p>
                </div>
              </>
            )}
          </div>

          <div className="lg:col-span-7 bg-card border rounded-2xl p-4">
            <p className="text-xs font-semibold text-muted-foreground mb-2">
              Evolutionary Fitness Convergence Curve
            </p>
            <div className="h-[190px]">
              <Line
                data={convergenceData}
                options={{
                  responsive: true,
                  maintainAspectRatio: false,
                  plugins: { legend: { position: 'top' } },
                  scales: { y: { suggestedMin: 0, suggestedMax: 1000 } },
                }}
              />
            </div>
          </div>
        </div>
      )}

      {/* Algorithm Comparison Table */}
      {comparisons.length > 0 && (
        <div className="bg-card border rounded-2xl p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Metaheuristic Benchmark Comparison</h3>
            {winner && (
              <span className="text-xs font-semibold px-3 py-1 rounded-full bg-emerald-500/10 text-emerald-600">
                Best Performer: {winner}
              </span>
            )}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="border-b text-muted-foreground">
                <tr>
                  <th className="py-2 pr-4">Algorithm</th>
                  <th className="py-2 pr-4">Fitness</th>
                  <th className="py-2 pr-4">Hard Conflicts</th>
                  <th className="py-2 pr-4">Soft Conflicts</th>
                  <th className="py-2">Execution Time</th>
                </tr>
              </thead>
              <tbody>
                {comparisons.map((c) => (
                  <tr key={c.algorithm} className="border-b last:border-0">
                    <td className="py-2.5 pr-4 font-semibold">{c.algorithm_label}</td>
                    <td className="py-2.5 pr-4 text-primary font-bold">{c.metrics.fitness}</td>
                    <td className="py-2.5 pr-4">{c.metrics.hard_conflicts}</td>
                    <td className="py-2.5 pr-4">{c.metrics.soft_conflicts}</td>
                    <td className="py-2.5">{c.metrics.execution_time_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Timetable Grid */}
      <div className="bg-card border rounded-2xl shadow-sm overflow-x-auto">
        <div className="min-w-[1000px] w-full">
          <div className="grid grid-cols-8 border-b bg-muted/30">
            <div className="p-4 border-r font-semibold text-center text-muted-foreground flex items-center justify-center">
              <Clock className="w-5 h-5 mr-2" />
              Time
            </div>
            {TIMES.map((t) => (
              <div key={t} className="p-4 border-r font-medium text-center text-sm">
                {t}
              </div>
            ))}
          </div>

          {DAYS.map((day, dIdx) => (
            <div key={day} className="grid grid-cols-8 border-b last:border-b-0">
              <div className="p-4 border-r font-semibold text-center bg-muted/10 flex items-center justify-center">
                {day}
              </div>

              {TIMES.map((time, tIdx) => {
                const slotId = dIdx * TIMES.length + tIdx;
                const items = slotLookup.get(slotId) || [];
                return (
                  <div
                    key={`${day}-${time}`}
                    className="p-2 border-r min-h-[115px] bg-background hover:bg-muted/10 transition-colors space-y-1.5"
                  >
                    {items.length > 0 ? (
                      items.map((entry, idx) => {
                        const subject = mockData.subjects.find((s) => s.id === entry.subject_id);
                        const room = mockData.classrooms.find((r) => r.id === entry.room_id);
                        const faculty = mockData.faculty.find((f) => f.id === entry.faculty_id);
                        return (
                          <motion.div
                            key={`${slotId}-${idx}`}
                            initial={{ opacity: 0, scale: 0.95 }}
                            animate={{ opacity: 1, scale: 1 }}
                            className="bg-primary/10 border border-primary/20 rounded-xl p-2.5 flex flex-col justify-between"
                          >
                            <div>
                              <div className="flex items-center justify-between gap-1">
                                <span className="text-[10px] font-bold text-primary">
                                  {subject?.code || `SUB-${entry.subject_id}`}
                                </span>
                                <span className="text-[10px] px-1.5 py-0.5 rounded bg-background/70 text-muted-foreground">
                                  Sec {entry.section_id}
                                </span>
                              </div>
                              <p
                                className="font-semibold text-xs text-foreground leading-tight truncate mt-0.5"
                                title={subject?.name}
                              >
                                {subject?.name || `Subject ${entry.subject_id}`}
                              </p>
                            </div>
                            <div className="mt-1.5 space-y-0.5">
                              <p className="text-[10px] text-muted-foreground flex items-center truncate">
                                <MapPin className="w-3 h-3 mr-1 shrink-0" />
                                {room?.roomNumber || `Room ${entry.room_id}`}
                              </p>
                              <p className="text-[10px] text-muted-foreground truncate">
                                {faculty?.name || `Faculty ${entry.faculty_id}`}
                              </p>
                            </div>
                          </motion.div>
                        );
                      })
                    ) : (
                      <div className="h-full w-full flex items-center justify-center text-[11px] text-muted-foreground/40">
                        {schedule.length === 0 ? 'Click Run CI Engine' : 'Free'}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
