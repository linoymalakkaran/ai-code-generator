import React from "react";
import { Link, useLocation } from "react-router-dom";
import { Button } from "../ui/button";
import { LoginDialog, RegisterDialog } from "../auth";
import { useAuth } from "@/context/AuthContext";
import { Avatar, AvatarFallback } from "../ui/avatar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "../ui/dropdown-menu";
import { LogOut, User } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import styles from "./navbar.module.scss";

interface NavbarProps {
  logoSrc?: string;
  logoAlt?: string;
  appName?: string;
  onLogin?: (email: string, password: string) => void;
  onAzureLogin?: () => void;
  onRegister?: (name: string, email: string, password: string) => void;
  onAzureRegister?: () => void;
}

const Navbar: React.FC<NavbarProps> = ({
  logoSrc = "/logo.png",
  logoAlt = "App Logo",
  appName = "ADP Code",
  onLogin,
  onAzureLogin,
  onRegister,
  onAzureRegister
}) => {
  const location = useLocation();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = React.useState(false);
  const { user, signOut, loginWithEmail, registerWithEmail, loginWithAzure } = useAuth();
  const { toast } = useToast();

  const isActiveLink = (href: string) => {
    return location.pathname === href;
  };

  const toggleMobileMenu = () => {
    setIsMobileMenuOpen(!isMobileMenuOpen);
  };

  const closeMobileMenu = () => {
    setIsMobileMenuOpen(false);
  };

  const handleLogout = async () => {
    try {
      await signOut();
      
      // Show success toast notification
      toast({
        title: "Logged out successfully",
        description: "You have been logged out of your account.",
        variant: "success",
      });
      
    } catch (error) {
      console.error('Error during logout:', error);
      
      // Show error toast notification
      toast({
        title: "Logout failed",
        description: "There was an error logging out. Please try again.",
        variant: "destructive",
      });
    }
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
            <span className={styles.appName}>{appName}</span>
          </Link>
        </div>

        {/* Navigation Links - Only show when user is logged in */}
        {user && (
          <div className={styles.navigation}>
            <Link
              to="/"
              className={`${styles.navLink} ${isActiveLink('/') ? styles.active : ''}`}
            >
              Home
            </Link>
            <Link
              to="/sessions"
              className={`${styles.navLink} ${isActiveLink('/sessions') ? styles.active : ''}`}
            >
              Sessions
            </Link>
          </div>
        )}

        {/* Authentication or User Info */}
        {!user ? (
          <div className={styles.authButtons}>
            <LoginDialog onLogin={onLogin || loginWithEmail} onAzureLogin={onAzureLogin || loginWithAzure}>
              <Button variant="ghost" size="sm" className={styles.loginButton}>
                Login
              </Button>
            </LoginDialog>
            <RegisterDialog onRegister={onRegister || registerWithEmail} onAzureRegister={onAzureRegister || loginWithAzure}>
              <Button variant="default" size="sm" className={`${styles.registerButton} hover:shadow-lg`}>
                Register
              </Button>
            </RegisterDialog>
          </div>
        ) : (
          <div className={styles.authButtons}>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button className={styles.avatarButton}>
                  <Avatar>
                    <AvatarFallback className="text-xl">
                      {(user.user_metadata?.name?.[0] || user.email?.[0] || "").toUpperCase()}
                    </AvatarFallback>
                  </Avatar>
                  <span className={styles.welcomeText}>
                    {user.user_metadata?.name || user.email}
                  </span>
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <DropdownMenuLabel className="font-normal">
                  <div className="flex flex-col space-y-1">
                    <p className="text-sm font-medium leading-none">
                      {user.user_metadata?.name || 'User'}
                    </p>
                    <p className="text-xs leading-none text-muted-foreground">
                      {user.email}
                    </p>
                  </div>
                </DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem asChild>
                  <Link to="/profile" className="flex items-center">
                    <User className="mr-2 h-4 w-4" />
                    <span>Profile</span>
                  </Link>
                </DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem 
                  onClick={handleLogout}
                  className="text-red-600 focus:text-red-600"
                >
                  <LogOut className="mr-2 h-4 w-4" />
                  <span>Log out</span>
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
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
            {/* Mobile Navigation Links - Only show when user is logged in */}
            {user && (
              <div className={styles.mobileNavigation}>
                <Link
                  to="/"
                  className={`${styles.mobileNavLink} ${isActiveLink('/') ? styles.active : ''}`}
                  onClick={closeMobileMenu}
                >
                  Home
                </Link>
                <Link
                  to="/sessions"
                  className={`${styles.mobileNavLink} ${isActiveLink('/sessions') ? styles.active : ''}`}
                  onClick={closeMobileMenu}
                >
                  Sessions
                </Link>
                <Link
                  to="/profile"
                  className={`${styles.mobileNavLink} ${isActiveLink('/profile') ? styles.active : ''}`}
                  onClick={closeMobileMenu}
                >
                  Profile
                </Link>
                <button
                  className={`${styles.mobileNavLink} ${styles.logoutButton}`}
                  onClick={() => {
                    handleLogout();
                    closeMobileMenu();
                  }}
                >
                  Log out
                </button>
              </div>
            )}

            {/* Mobile Authentication Buttons - Only show when user is NOT logged in */}
            {!user && (
              <div className={styles.mobileAuthButtons}>
                <LoginDialog
                  onLogin={async (email, password) => {
                    if (onLogin) {
                      await onLogin(email, password);
                    } else {
                      await loginWithEmail(email, password);
                    }
                    closeMobileMenu();
                  }}
                  onAzureLogin={async () => {
                    if (onAzureLogin) {
                      await onAzureLogin();
                    } else {
                      await loginWithAzure();
                    }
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
                  onRegister={async (name, email, password) => {
                    if (onRegister) {
                      await onRegister(name, email, password);
                    } else {
                      await registerWithEmail(name, email, password);
                    }
                    closeMobileMenu();
                  }}
                  onAzureRegister={async () => {
                    if (onAzureRegister) {
                      await onAzureRegister();
                    } else {
                      await loginWithAzure();
                    }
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
            )}
          </div>
        </div>
      )}
    </nav>
  );
};

export default Navbar;