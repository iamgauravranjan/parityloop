import { BrowserRouter, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import UploadPlaceholder from './pages/upload/UploadPlaceholder'
import RunPlaceholder from './pages/run/RunPlaceholder'
import ReviewPage from './pages/review/ReviewPage'
import ParityPage from './pages/parity/ParityPage'
import AttemptsPlaceholder from './pages/attempts/AttemptsPlaceholder'
import ComparePage from './pages/compare/ComparePage'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<UploadPlaceholder />} />
          <Route path="/jobs/:jobId" element={<RunPlaceholder />} />
          <Route path="/jobs/:jobId/review" element={<ReviewPage />} />
          <Route path="/jobs/:jobId/parity" element={<ParityPage />} />
          <Route path="/jobs/:jobId/attempts" element={<AttemptsPlaceholder />} />
          <Route path="/compare" element={<ComparePage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
