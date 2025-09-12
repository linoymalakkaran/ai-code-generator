import React from "react";
import { Link, useLocation } from "react-router-dom";
import { Button } from "../ui/button";
import { LoginDialog, RegisterDialog } from "../auth";
import { useAuth } from "@/context/AuthContext";
import { Avatar, AvatarFallback } from "../ui/avatar";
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
  onLogin?: (email: string, password: string) => void;
  onAzureLogin?: () => void;
  onRegister?: (name: string, email: string, password: string) => void;
  onAzureRegister?: () => void;
  /** Show Create page link */
  showCreate?: boolean;
  /** Show Sessions page link */
  showSessions?: boolean;
}

const defaultDemoLinks: DemoLink[] = [
  {
    label: "Dashboard",
    href: "/dashboard",
    description: "View analytics and insights"
  },

];

const Navbar: React.FC<NavbarProps> = ({
  logoSrc = "/logo.png",
  logoAlt = "App Logo",
  appName = "ADP Code",
  demoLinks = defaultDemoLinks,
  onLogin,
  onAzureLogin,
  onRegister,
  onAzureRegister,
  showCreate = false,
  showSessions = false
}) => {
  const location = useLocation();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = React.useState(false);
  const { user } = useAuth();

  const isActiveLink = (href: string) => {
    return location.pathname === href;
  };

  const toggleMobileMenu = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

  const closeMobileMenu = () => {
    setIsMobileMenuOpen(false);
  };

  // Close mobile menu when route changes
  React.useEffect(() => {
    closeMobileMenu();
  }, [location.pathname]);

  // Close mobile menu when pressing Escape key
  React.useEffect(() => {
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        closeMobileMenu();
      }
    };

    if (isMobileMenuOpen) {
      document.addEventListener('keydown', handleEscape);
      // Prevent body scroll when mobile menu is open
      document.body.style.overflow = 'hidden';
    } else {
      document.body.style.overflow = 'unset';
    }

    return () => {
      document.removeEventListener('keydown', handleEscape);
      document.body.style.overflow = 'unset';
    };
  }, [isMobileMenuOpen]);

  return (
    <nav className={`${styles.navbar} shadow-md`}>
      <div className={styles.container}>
        {/* Logo and App Name */}
        <div className={styles.brand}>
          <Link to="/" className={styles.brandLink}>
            <img 
              src={logoSrc} 
              alt={logoAlt} 
              width={96}
              height={96}
              className={styles.logo}
              onError={(e) => {
                // Fallback if logo doesn't load
                (e.target as HTMLImageElement).style.display = 'none';
              }}
            />
            <span  className={styles.appName}>{appName}</span>
          </Link>
        </div>

        {/* Navigation Links */}
        <div className={styles.navigation}>
          {demoLinks.map((link, index) => (
            <Link
              key={index}
              to={link.href}
              className={`${styles.navLink} ${isActiveLink(link.href) ? styles.active : ''}`}
              title={link.description}
            >
              {link.label}
            </Link>
          ))}
          {showCreate && (
            <Link
              to="/create"
              className={`${styles.navLink} ${isActiveLink('/create') ? styles.active : ''}`}
            >
              Create
            </Link>
          )}
          {showSessions && (
            <Link
              to="/sessions"
              className={`${styles.navLink} ${isActiveLink('/sessions') ? styles.active : ''}`}
            >
              Sessions
            </Link>
          )}
        </div>

        {/* Authentication or User Info */}
        {!user ? (
          <div className={styles.authButtons}>
            <LoginDialog onLogin={onLogin} onAzureLogin={onAzureLogin}>
              <Button variant="ghost" size="sm" className={styles.loginButton}>
                Login
              </Button>
            </LoginDialog>
            <RegisterDialog onRegister={onRegister} onAzureRegister={onAzureRegister}>
              <Button variant="default" size="sm" className={`${styles.registerButton} hover:shadow-lg`}>
                Register
              </Button>
            </RegisterDialog>
          </div>
        ) : (
          <div className={styles.authButtons}>
            <Avatar>
              <AvatarFallback className="text-xl">
                {(user.user_metadata?.name?.[0] || user.email?.[0] || "").toUpperCase()}
              </AvatarFallback>
            </Avatar>
            <span className={styles.welcomeText}>
              Welcome {user.user_metadata?.name || user.email}
            </span>
          </div>
        )}

        {/* Mobile Menu Button */}
        <button 
          className={styles.mobileMenuButton}
          onClick={toggleMobileMenu}
          aria-label="Toggle mobile menu"
        >
          <svg
            className={`${styles.hamburger} ${isMobileMenuOpen ? styles.open : ''}`}
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            xmlns="http://www.w3.org/2000/svg"
          >
            {isMobileMenuOpen ? (
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M6 18L18 6M6 6l12 12"
              />
            ) : (
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M4 6h16M4 12h16M4 18h16"
              />
            )}
          </svg>
        </button>
      </div>

      {/* Mobile Menu Overlay */}
      {isMobileMenuOpen && (
        <div 
          className={`${styles.mobileMenuOverlay} ${isMobileMenuOpen ? styles.open : ''}`} 
          onClick={closeMobileMenu}
        >
          <div 
            className={`${styles.mobileMenu} ${isMobileMenuOpen ? styles.open : ''}`} 
            onClick={(e) => e.stopPropagation()}
          >
            {/* Mobile Navigation Links */}
            <div className={styles.mobileNavigation}>
              {demoLinks.map((link, index) => (
                <Link
                  key={index}
                  to={link.href}
                  className={`${styles.mobileNavLink} ${
                    isActiveLink(link.href) ? styles.active : ''
                  }`}
                  title={link.description}
                  onClick={closeMobileMenu}
                >
                  {link.label}
                </Link>
              ))}
            </div>

            {/* Mobile Authentication Buttons */}
            <div className={styles.mobileAuthButtons}>
              <LoginDialog 
                onLogin={(email, password) => {
                  if (onLogin) onLogin(email, password);
                  closeMobileMenu();
                }}
                onAzureLogin={() => {
                  if (onAzureLogin) onAzureLogin();
                  closeMobileMenu();
                }}
              >
                <Button
                  variant="ghost"
                  size="sm"
                  className={styles.mobileLoginButton}
                >
                  Login
                </Button>
              </LoginDialog>
              <RegisterDialog 
                onRegister={(name, email, password) => {
                  if (onRegister) onRegister(name, email, password);
                  closeMobileMenu();
                }}
                onAzureRegister={() => {
                  if (onAzureRegister) onAzureRegister();
                  closeMobileMenu();
                }}
              >
                <Button
                  variant="default"
                  size="sm"
                  className={styles.mobileRegisterButton}
                >
                  Register
                </Button>
              </RegisterDialog>
            </div>
          </div>
        </div>
      )}
    </nav>
  );
};

export default Navbar;