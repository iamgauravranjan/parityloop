import { BrowserRouter, Route, Routes } from 'react-router-dom'
import RequireLogin from './auth/RequireLogin'
import Layout from './components/Layout'
import TrapsPage from './pages/traps/TrapsPage'
import UploadPage from './pages/upload/UploadPage'
import LoginPage from './pages/login/LoginPage'
import RunsPage from './pages/runs/RunsPage'
import ActivityPage from './pages/activity/ActivityPage'
import RunPage from './pages/run/RunPage'
import CodePage from './pages/code/CodePage'
import LogicPage from './pages/logic/LogicPage'
import ReviewPage from './pages/review/ReviewPage'
import ParityPage from './pages/parity/ParityPage'
import AttemptsPage from './pages/attempts/AttemptsPage'
import NotFoundPage from './pages/NotFoundPage'
import TestCasesPage from './pages/testcases/TestCasesPage'
import VerifyPage from './pages/verify/VerifyPage'
import ComparePage from './pages/compare/ComparePage'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<RequireLogin />}>
          <Route element={<Layout />}>
            <Route path="/" element={<UploadPage />} />
            <Route path="/jobs/:jobId" element={<RunPage />} />
            <Route path="/jobs/:jobId/code" element={<CodePage />} />
            <Route path="/jobs/:jobId/traps" element={<TrapsPage />} />
            <Route path="/jobs/:jobId/logic" element={<LogicPage />} />
            <Route path="/jobs/:jobId/review" element={<ReviewPage />} />
            <Route path="/jobs/:jobId/parity" element={<ParityPage />} />
            <Route path="/jobs/:jobId/attempts" element={<AttemptsPage />} />
            <Route path="/jobs/:jobId/verify" element={<VerifyPage />} />
            <Route path="/jobs/:jobId/tests" element={<TestCasesPage />} />
            <Route path="/tests" element={<TestCasesPage />} />
            <Route path="/verify" element={<VerifyPage />} />
            <Route path="/runs" element={<RunsPage />} />
            <Route path="/activity" element={<ActivityPage />} />
            <Route path="/compare" element={<ComparePage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
