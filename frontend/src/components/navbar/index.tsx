import React from "react";
import { Link, useLocation } from "react-router-dom";
import { Button } from "../ui/button";
import styles from "./navbar.module.scss";

interface DemoLink {
  label: string;
  href: string;
  description?: string;
}

interface NavbarProps {
  logoSrc?: string;
  logoAlt?: string;
  appName?: string;
  demoLinks?: DemoLink[];
  onLogin?: () => void;
  onRegister?: () => void;
}

const defaultDemoLinks: DemoLink[] = [
  {
    label: "Dashboard",
    href: "/dashboard",
    description: "View analytics and insights"
  },
  {
    label: "Create",
    href: "/create",
    description: "Create new content"
  },
  {
    label: "Gallery",
    href: "/gallery",
    description: "Browse examples"
  },
  {
    label: "API Docs",
    href: "/docs",
    description: "Developer documentation"
  }
];

const Navbar: React.FC<NavbarProps> = ({
  logoSrc = "/logo.png",
  logoAlt = "App Logo",
  appName = "ADP Code",
  demoLinks = defaultDemoLinks,
  onLogin,
  onRegister
}) => {
  const location = useLocation();

  const handleLogin = () => {
    if (onLogin) {
      onLogin();
    } else {
      // Default login behavior
      console.log("Login clicked");
    }
  };

  const handleRegister = () => {
    if (onRegister) {
      onRegister();
    } else {
      // Default register behavior
      console.log("Register clicked");
    }
  };

  const isActiveLink = (href: string) => {
    return location.pathname === href;
  };

  return (
    <nav className={`${styles.navbar} shadow-md`}>
      <div className={styles.container}>
        {/* Logo and App Name */}
        <div className={styles.brand}>
          <Link to="/" className={styles.brandLink}>
            <img 
              src={logoSrc} 
              alt={logoAlt} 
              className={styles.logo}
              onError={(e) => {
                // Fallback if logo doesn't load
                (e.target as HTMLImageElement).style.display = 'none';
              }}
            />
            <span className={styles.appName}>{appName}</span>
          </Link>
        </div>

        {/* Demo Navigation Links */}
        <div className={styles.navigation}>
          {demoLinks.map((link, index) => (
            <Link
              key={index}
              to={link.href}
              className={`${styles.navLink} ${
                isActiveLink(link.href) ? styles.active : ''
              }`}
              title={link.description}
            >
              {link.label}
            </Link>
          ))}
        </div>

        {/* Authentication Buttons */}
        <div className={styles.authButtons}>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleLogin}
            className={styles.loginButton}
          >
            Login
          </Button>
          <Button
            variant="default"
            size="sm"
            onClick={handleRegister}
            className={`${styles.registerButton} hover:shadow-lg`}
          >
            Register
          </Button>
        </div>

        {/* Mobile Menu Button */}
        <button className={styles.mobileMenuButton}>
          <svg
            className={styles.hamburger}
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            xmlns="http://www.w3.org/2000/svg"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M4 6h16M4 12h16M4 18h16"
            />
          </svg>
        </button>
      </div>
    </nav>
  );
};

export default Navbar; 