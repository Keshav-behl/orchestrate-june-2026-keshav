import React from 'react';
import { BrowserRouter, Routes, Route, NavLink } from 'react-router-dom';
import { Shield, BarChart2, Users, FileText } from 'lucide-react';
import { ClaimSubmit } from './pages/ClaimSubmit';
import { ClaimStatus } from './pages/ClaimStatus';
import { HumanReviewQueue } from './pages/HumanReviewQueue';
import { Analytics } from './pages/Analytics';
import './styles/tailwind.css';

function NavBar() {
  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
      isActive
        ? 'bg-blue-100 text-blue-700'
        : 'text-gray-600 hover:bg-gray-100'
    }`;

  return (
    <nav className="bg-white border-b border-gray-200 sticky top-0 z-50">
      <div className="max-w-5xl mx-auto px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Shield size={20} className="text-blue-600" />
          <span className="font-bold text-gray-900">ClaimVerify</span>
          <span className="badge bg-blue-100 text-blue-700 ml-2 text-xs">AI-Powered</span>
        </div>
        <div className="flex items-center gap-1">
          <NavLink to="/submit" className={linkClass}>
            <FileText size={16} /> Submit
          </NavLink>
          <NavLink to="/analytics" className={linkClass}>
            <BarChart2 size={16} /> Analytics
          </NavLink>
          <NavLink to="/review" className={linkClass}>
            <Users size={16} /> Review Queue
          </NavLink>
        </div>
      </div>
    </nav>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-gray-50">
        <NavBar />
        <main>
          <Routes>
            <Route path="/" element={<ClaimSubmit />} />
            <Route path="/submit" element={<ClaimSubmit />} />
            <Route path="/claims/:id" element={<ClaimStatus />} />
            <Route path="/review" element={<HumanReviewQueue />} />
            <Route path="/analytics" element={<Analytics />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}
