import { Link, Route, Routes } from "react-router";

import RecipeDetail from "./pages/RecipeDetail.jsx";
import RecipeList from "./pages/RecipeList.jsx";

function App() {
  return (
    <>
      <header className="site-header">
        <Link to="/" className="logo">Simmer</Link>
      </header>
      <main className="container">
        <Routes>
          <Route path="/" element={<RecipeList />} />
          <Route path="/recipes/:slug" element={<RecipeDetail />} />
          <Route path="*" element={<p className="status">Page not found.</p>} />
        </Routes>
      </main>
    </>
  );
}

export default App;