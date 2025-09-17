import React, { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "../ui/dialog";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { useToast } from "@/hooks/use-toast";

interface LoginDialogProps {
  children?: React.ReactNode;
  onLogin?: (email: string, password: string) => void;
  onAzureLogin?: () => void;
  /** Controlled open state */
  open?: boolean;
  /** Controlled onOpenChange callback */
  onOpenChange?: (open: boolean) => void;
}

const LoginDialog: React.FC<LoginDialogProps> = ({ children, onLogin, onAzureLogin, open, onOpenChange }) => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const { toast } = useToast();
  // Support controlled or uncontrolled open state
  const [internalOpen, setInternalOpen] = useState(false);
    const isOpen = open ?? internalOpen;
    const handleOpenChange = (val: boolean) => {
      if (onOpenChange) onOpenChange(val);
      else setInternalOpen(val);
    };

  const handleAzureLogin = async () => {
    setIsLoading(true);
    try {
      if (onAzureLogin) {
        await onAzureLogin();
        toast({
          title: "Login",
          description: "Please wait while we redirect you to the Azure login.",
          variant: "success",
        });
      } else {
        console.log("Azure login clicked");
      }
        handleOpenChange(false);
    } catch (error) {
      console.error("Azure login error:", error);
      toast({
        title: "Login failed",
        description: "There was an error logging in. Please try again.",
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password) return;

    setIsLoading(true);
    try {
      if (onLogin) {
        await onLogin(email, password);
        toast({
          title: "Login successful",
          description: "You have been logged in successfully.",
          variant: "success",
        });
      }
      // Close dialog on successful login
        handleOpenChange(false);
      // Reset form
      setEmail("");
      setPassword("");
    } catch (error) {
      console.error("Login error:", error);
      toast({
        title: "Login failed",
        description: "There was an error logging in. Please try again.",
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

    return (
      <Dialog open={isOpen} onOpenChange={handleOpenChange}>
      <DialogTrigger asChild>
        {children}
      </DialogTrigger>
      <DialogContent className="sm:max-w-[425px] bg-white border border-gray-200">
        <DialogHeader>
          <DialogTitle className="text-gray-900">Sign In</DialogTitle>
          <DialogDescription className="text-gray-600">
            Enter your email and password to sign in to your account.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4 mt-4">
          {/* Azure Login Button */}
          <div className="space-y-4">
            <Button
              type="button"
              onClick={handleAzureLogin}
              disabled={isLoading}
              className="w-full bg-white border-2 border-blue-600 text-blue-600 hover:bg-blue-50 flex items-center justify-center gap-2"
            >
              <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
                <path d="M11.4 24H0V12.6h11.4V24zM24 24H12.6V12.6H24V24zM11.4 11.4H0V0h11.4v11.4z"/>
                <path d="M24 11.4H12.6V0H24v11.4z" fill="#00BCF2"/>
              </svg>
              Sign in with Azure
            </Button>
            
            <div className="relative">
              <div className="absolute inset-0 flex items-center">
                <span className="w-full border-t border-gray-300" />
              </div>
              <div className="relative flex justify-center text-xs uppercase">
                <span className="bg-white px-2 text-gray-500">Or continue with email</span>
              </div>
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="email" className="text-gray-700">
              Email
            </Label>
            <Input
              id="email"
              type="email"
              placeholder="Enter your email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="bg-white border-gray-300 text-gray-900 placeholder-gray-500 focus:border-blue-500 focus:ring-blue-500"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="password" className="text-gray-700">
              Password
            </Label>
            <Input
              id="password"
              type="password"
              placeholder="Enter your password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className="bg-white border-gray-300 text-gray-900 placeholder-gray-500 focus:border-blue-500 focus:ring-blue-500"
            />
          </div>
          <div className="flex flex-col space-y-2 pt-2">
            <Button
              type="submit"
              disabled={isLoading || !email || !password}
              className="w-full bg-primary hover:shadow-md text-white"
            >
              {isLoading ? "Signing in..." : "Sign In"}
            </Button>
   
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
};

export default LoginDialog;
