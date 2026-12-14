import { Link, Route, Routes } from "react-router";

import { useAuth } from "./auth/useAuth.js";
import LoginPage from "./pages/LoginPage.jsx";
import RecipeDetail from "./pages/RecipeDetail.jsx";
import RecipeList from "./pages/RecipeList.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";

function SiteHeader() {
  const { user, loading, logout } = useAuth();

  return (
    <header className="site-header">
      <Link to="/" className="logo">Simmer</Link>
      <nav className="site-nav">
        {loading ? null : user ? (
          <>
            <span className="muted">Hi, {user.username}</span>
            <button type="button" className="link-button" onClick={logout}>Log out</button>
          </>
        ) : (
          <>
            <Link to="/login">Log in</Link>
            <Link to="/register" className="button-link">Sign up</Link>
          </>
        )}
      </nav>
    </header>
  );
}

function App() {
  return (
    <>
      <SiteHeader />
      <main className="container">
        <Routes>
          <Route path="/" element={<RecipeList />} />
          <Route path="/recipes/:slug" element={<RecipeDetail />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="*" element={<p className="status">Page not found.</p>} />
        </Routes>
      </main>
    </>
  );
}

export default App;