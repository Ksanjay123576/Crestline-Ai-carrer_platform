
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import Login from "./Pages/Login";
import Register from "./Pages/Register";
import Dashboard from "./Pages/Dashboard";
import Jobs from "./Pages/Jobs";
import JobTracking from "./Pages/JobTracking";
import Resume from "./Pages/Resume";
import Profile from "./Pages/Profile";
import Landing from "./Pages/Landing";
import Assessments from "./Pages/Assessments";
import TakeAssessment from "./Pages/TakeAssessment";
import AssessmentResult from "./Pages/AssessmentResult";
import Interviews from "./Pages/Interviews";
import InterviewSession from "./Pages/InterviewSession";

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />

          <Route element={<ProtectedRoute />}>
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/jobs" element={<Jobs />} />
            <Route path="/job-tracking" element={<JobTracking />} />
            <Route path="/resumes" element={<Resume />} />
            <Route path="/profile" element={<Profile />} />
            <Route path="/assessments" element={<Assessments />} />
            <Route path="/assessments/:assessmentId/take" element={<TakeAssessment />} />
            <Route path="/assessments/results/:attemptId" element={<AssessmentResult />} />
            <Route path="/interviews" element={<Interviews />} />
            <Route path="/interviews/:sessionId" element={<InterviewSession />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
