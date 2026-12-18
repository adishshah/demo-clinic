import { Navigate, Route, Routes } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import Home from "@/pages/Home";
import PatientChat from "@/pages/PatientChat";
import AdminLogin from "@/pages/admin/Login";
import AdminOverview from "@/pages/admin/Overview";
import AdminAppointments from "@/pages/admin/Appointments";
import AdminPatients from "@/pages/admin/Patients";
import AdminDoctors from "@/pages/admin/Doctors";
import AdminPayments from "@/pages/admin/Payments";
import AdminNotifications from "@/pages/admin/Notifications";
import AdminFaqs from "@/pages/admin/Faqs";
import AdminEnquiries from "@/pages/admin/Enquiries";
import { ProtectedAdmin } from "@/components/admin/ProtectedAdmin";

// One <Route> per page in src/pages; BrowserRouter already wraps this in main.tsx.
export default function App() {
  return (
    <>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/patient" element={<PatientChat />} />
        <Route path="/admin/login" element={<AdminLogin />} />
        <Route path="/admin" element={<ProtectedAdmin />}>
          <Route index element={<AdminOverview />} />
          <Route path="appointments" element={<AdminAppointments />} />
          <Route path="patients" element={<AdminPatients />} />
          <Route path="doctors" element={<AdminDoctors />} />
          <Route path="payments" element={<AdminPayments />} />
          <Route path="notifications" element={<AdminNotifications />} />
          <Route path="faqs" element={<AdminFaqs />} />
          <Route path="enquiries" element={<AdminEnquiries />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <Toaster richColors position="bottom-right" />
    </>
  );
}
