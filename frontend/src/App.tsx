import { lazy, Suspense } from "react";
import { Helmet } from "react-helmet-async";
import { BrowserRouter, Route, Routes, useLocation } from "react-router-dom";

import { AuthProvider } from "./lib/AuthContext";
import { ThemeProvider } from "./lib/ThemeContext";
import { NavBar } from "./components/layout/NavBar";
import { SiteFooter } from "./components/layout/SiteFooter";
import { ErrorBoundary } from "./components/ui/ErrorBoundary";
import { SupportHub } from "./components/ui/SupportHub";
import { ScrollToTop } from "./components/ui/ScrollToTop";
import { CookieConsent } from "./components/ui/CookieConsent";
import { PWAInstallPrompt } from "./components/ui/PWAInstallPrompt";
import { ProtectedRoute } from "./components/auth/ProtectedRoute";

import { LandingPage } from "./pages/LandingPage";
const DiscoverPage = lazy(() => import("./pages/DiscoverPage").then(module => ({ default: module.DiscoverPage })));
const PropertyDetailPage = lazy(() => import("./pages/PropertyDetailPage").then(module => ({ default: module.PropertyDetailPage })));
const LoginPage = lazy(() => import("./pages/LoginPage").then(module => ({ default: module.LoginPage })));
const HomePage = lazy(() => import("./pages/HomePage").then(module => ({ default: module.HomePage })));
const ProfilePage = lazy(() => import("./pages/ProfilePage").then(module => ({ default: module.ProfilePage })));
const ShortlistsPage = lazy(() => import("./pages/ShortlistsPage").then(module => ({ default: module.ShortlistsPage })));
const AlertsPage = lazy(() => import("./pages/AlertsPage").then(module => ({ default: module.AlertsPage })));
const OwnerDashboardPage = lazy(() => import("./pages/OwnerDashboardPage").then(module => ({ default: module.OwnerDashboardPage })));
const AdminDashboardPage = lazy(() => import("./pages/AdminDashboardPage").then(module => ({ default: module.AdminDashboardPage })));
const AdminCollegesPage = lazy(() => import("./pages/AdminCollegesPage").then(module => ({ default: module.AdminCollegesPage })));
const AdminUsersPage = lazy(() => import("./pages/AdminUsersPage").then(module => ({ default: module.AdminUsersPage })));
const NotFoundPage = lazy(() => import("./pages/NotFoundPage").then(module => ({ default: module.NotFoundPage })));
const PrivacyPolicyPage = lazy(() => import("./pages/PrivacyPolicyPage").then(module => ({ default: module.PrivacyPolicyPage })));
const TermsOfServicePage = lazy(() => import("./pages/TermsOfServicePage").then(module => ({ default: module.TermsOfServicePage })));

const pageMetadata: Record<string, [string, string]> = {
  "/": ["Find Student Rentals Near Your Campus", "Discover PGs, flats and hostels near your college by distance, budget and amenities."],
  "/discover": ["Discover Student Housing", "Filter student rentals by city, college, budget and amenities."],
  "/home": ["Campus Rentals", "Explore rentals around your college."],
  "/login": ["Choose an Account", "Choose a student or property owner account."],
  "/login/student": ["Student Sign In", "Sign in to save listings and contact property owners."],
  "/login/owner": ["Owner Sign In", "Sign in to manage your properties and inquiries."],
  "/admin-login": ["Administrator Sign In", "Sign in to manage NearMyColleges."],
  "/profile": ["Profile", "Manage your account details."],
  "/shortlists": ["Shortlist", "View and compare your saved properties."],
  "/alerts": ["Saved Searches", "Save a rental search and open its current matches."],
  "/owner": ["Owner Dashboard", "Manage property listings and inquiries."],
  "/admin": ["Admin Dashboard", "Review listings and marketplace activity."],
  "/admin/colleges": ["Manage Colleges", "Manage campuses in the rental directory."],
  "/admin/users": ["Manage Users", "Manage marketplace accounts."],
  "/privacy-policy": ["Privacy Policy", "Read how NearMyColleges handles your information."],
  "/terms-of-service": ["Terms of Service", "Read the terms for using NearMyColleges."],
};

function PageMetadata() {
  const { pathname } = useLocation();
  const [label, description] = pageMetadata[pathname] ?? (pathname.startsWith("/properties/")
    ? ["Property Details", "View rental details near campus."]
    : ["Page Not Found", "This page could not be found."]);
  const title = label + " | NearMyColleges";
  return <Helmet>
    <title>{title}</title>
    <meta name="description" content={description} />
    <meta property="og:title" content={title} />
    <meta property="og:description" content={description} />
  </Helmet>;
}

export default function App() {
  return (
    <BrowserRouter>
      <ScrollToTop />
      <ThemeProvider>
        <AuthProvider>
          <ErrorBoundary>
          <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-black dark:text-white">
            <PageMetadata />
            <NavBar />
            <Suspense fallback={<main role="status" className="p-8">Loading page...</main>}>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/discover" element={<DiscoverPage />} />
              <Route path="/home" element={<HomePage />} />
              <Route path="/properties/:propertyId" element={<PropertyDetailPage />} />

              {/* Auth — Step 1: role selection */}
              <Route path="/login" element={<LoginPage />} />
              {/* Auth — Step 2: role-specific login forms */}
              <Route path="/login/student" element={<LoginPage forceRole="student" />} />
              <Route path="/login/owner" element={<LoginPage forceRole="owner" />} />
              {/* Hidden admin login */}
              <Route path="/admin-login" element={<LoginPage forceRole="admin" />} />

              {/* Authenticated routes */}
              <Route element={<ProtectedRoute />}>
                <Route path="/profile" element={<ProfilePage />} />
                <Route path="/shortlists" element={<ShortlistsPage />} />
                <Route path="/alerts" element={<AlertsPage />} />
              </Route>

              {/* Owner routes */}
              <Route element={<ProtectedRoute role="owner" />}>
                <Route path="/owner" element={<OwnerDashboardPage />} />
              </Route>

              {/* Admin routes */}
              <Route element={<ProtectedRoute role="admin" />}>
                <Route path="/admin" element={<AdminDashboardPage />} />
                <Route path="/admin/colleges" element={<AdminCollegesPage />} />
                <Route path="/admin/users" element={<AdminUsersPage />} />
              </Route>

              {/* Legal pages */}
              <Route path="/privacy-policy" element={<PrivacyPolicyPage />} />
              <Route path="/terms-of-service" element={<TermsOfServicePage />} />

              {/* Catch-all 404 route */}
              <Route path="*" element={<NotFoundPage />} />
            </Routes>
            </Suspense>
            <SiteFooter />
            <SupportHub />
            <CookieConsent />
            <PWAInstallPrompt />
          </div>
        </ErrorBoundary>
      </AuthProvider>
      </ThemeProvider>
    </BrowserRouter>
  );
}
