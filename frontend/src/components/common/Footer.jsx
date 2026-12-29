import React from 'react';
import { Link } from 'react-router-dom';

const Footer = () => {
  return (
    <footer className="relative bg-surface-container-high/70 backdrop-blur-md w-full py-12 border-t border-outline-variant/30 mt-auto overflow-hidden">
      <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-primary/40 to-transparent" />
      <div className="max-w-screen-2xl mx-auto px-8 grid grid-cols-1 md:grid-cols-2 gap-8 items-center">
        <div className="flex flex-col gap-2">
          <Link to="/" className="group font-headline text-xl text-on-surface font-bold flex items-center gap-3 w-fit">
            <img
              src="/logo.jpg"
              alt="ODAIHUB Logo"
              className="w-8 h-8 rounded-full object-cover shadow-sm border border-outline-variant/40 transition-transform duration-300 group-hover:scale-110"
            />
            <span className="transition-colors group-hover:text-primary">ODAIHUB Educational Systems</span>
          </Link>
          <p className="font-body text-sm text-on-surface-variant">
            © 2026 ODAIHUB Educational Systems. Production-Ready Analytics Infrastructure.
          </p>
        </div>
        <div className="flex flex-wrap md:justify-end gap-6 font-body text-sm text-on-surface-variant">
          <Link to="/about" className="hover:text-primary transition-colors relative py-0.5 after:content-[''] after:absolute after:bottom-0 after:left-0 after:w-0 after:h-px after:bg-primary after:transition-all hover:after:w-full">About</Link>
          <Link to="/verify-certificate" className="hover:text-primary transition-colors relative py-0.5 after:content-[''] after:absolute after:bottom-0 after:left-0 after:w-0 after:h-px after:bg-primary after:transition-all hover:after:w-full">Verify Certificate</Link>
          <Link to="/privacy-policy" className="hover:text-primary transition-colors relative py-0.5 after:content-[''] after:absolute after:bottom-0 after:left-0 after:w-0 after:h-px after:bg-primary after:transition-all hover:after:w-full">Privacy Policy</Link>
          <Link to="/terms" className="hover:text-primary transition-colors relative py-0.5 after:content-[''] after:absolute after:bottom-0 after:left-0 after:w-0 after:h-px after:bg-primary after:transition-all hover:after:w-full">Terms of Service</Link>
          <Link to="/contact" className="hover:text-primary transition-colors relative py-0.5 after:content-[''] after:absolute after:bottom-0 after:left-0 after:w-0 after:h-px after:bg-primary after:transition-all hover:after:w-full">Support & Contact</Link>
        </div>
      </div>
    </footer>
  );
};

export default Footer;
