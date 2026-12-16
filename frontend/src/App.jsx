import { Link, Route, Routes } from "react-router";

import { useAuth } from "./auth/useAuth.js";
import LoginPage from "./pages/LoginPage.jsx";
import RecipeDetail from "./pages/RecipeDetail.jsx";
import RecipeList from "./pages/RecipeList.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";
import RecipeFormPage from "./pages/RecipeFormPage.jsx";
import RecipeBox from "./pages/RecipeBox.jsx";
import CookMode from "./pages/CookMode.jsx";
import ShoppingList from "./pages/ShoppingList.jsx";

function SiteHeader() {
  const { user, loading, logout } = useAuth();

  return (
    <header className="site-header">
      <Link to="/" className="logo">Simmer</Link>
      <nav className="site-nav">
        {loading ? null : user ? (
          <>
            <Link to="/recipes/new">New recipe</Link>
            <Link to="/shopping">Shopping list</Link>
            <Link to="/box">Recipe box</Link>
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
          <Route path="/recipes/new" element={<RecipeFormPage key="new" />} />
          <Route path="/recipes/:slug/edit" element={<RecipeFormPage key="edit" />} />
          <Route path="/box" element={<RecipeBox />} />
          <Route path="/recipes/:slug/cook" element={<CookMode />} />
          <Route path="/shopping" element={<ShoppingList />} />
          <Route path="*" element={<p className="status">Page not found.</p>} />
        </Routes>
      </main>
    </>
  );
}

export default App;