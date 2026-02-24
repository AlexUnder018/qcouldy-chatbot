import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
    Card,
    CardHeader,
    CardTitle,
    CardDescription,
    CardContent,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { MessageSquare, CheckCircle2, AlertCircle } from "lucide-react";

export default function LoginPage() {
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [confirmPassword, setConfirmPassword] = useState("");
    const [isRegister, setIsRegister] = useState(false);
    const [error, setError] = useState("");
    const [validationErrors, setValidationErrors] = useState<string[]>([]);
    const [loading, setLoading] = useState(false);
    const { login, register } = useAuth();
    const navigate = useNavigate();

    // Email validation
    const isValidEmail = (email: string) => {
        return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
    };

    // Password strength calculation
    const getPasswordStrength = (pwd: string) => {
        if (!pwd) return { score: 0, label: "", color: "" };
        
        let score = 0;
        if (pwd.length >= 6) score++;
        if (pwd.length >= 10) score++;
        if (/[a-z]/.test(pwd) && /[A-Z]/.test(pwd)) score++;
        if (/\d/.test(pwd)) score++;
        if (/[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>/?]/.test(pwd)) score++;

        if (score <= 1) return { score, label: "Weak", color: "bg-red-500" };
        if (score <= 3) return { score, label: "Fair", color: "bg-yellow-500" };
        if (score <= 4) return { score, label: "Good", color: "bg-blue-500" };
        return { score, label: "Strong", color: "bg-green-500" };
    };

    const passwordStrength = getPasswordStrength(password);

    // Form validation
    const validateForm = () => {
        const errors: string[] = [];

        if (!email.trim()) {
            errors.push("Email is required");
        } else if (!isValidEmail(email)) {
            errors.push("Please enter a valid email address");
        }

        if (!password) {
            errors.push("Password is required");
        } else if (isRegister) {
            if (password.length < 6) {
                errors.push("Password must be at least 6 characters");
            }
            if (!/[A-Z]/.test(password)) {
                errors.push("Password must contain at least one uppercase letter");
            }
            if (!/[a-z]/.test(password)) {
                errors.push("Password must contain at least one lowercase letter");
            }
            if (!/\d/.test(password)) {
                errors.push("Password must contain at least one digit");
            }
            if (!/[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>/?]/.test(password)) {
                errors.push("Password must contain at least one special character (!@#$%^&*...)");
            }
        }

        if (isRegister) {
            if (!confirmPassword) {
                errors.push("Please confirm your password");
            } else if (password !== confirmPassword) {
                errors.push("Passwords do not match");
            }
        }

        setValidationErrors(errors);
        return errors.length === 0;
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setError("");
        
        // Validate form
        if (!validateForm()) {
            return;
        }
        
        setLoading(true);
        try {
            if (isRegister) {
                await register(email, password);
                // Only auto-login if registration succeeds
                await login(email, password);
            } else {
                await login(email, password);
            }
            navigate("/");
        } catch (err: unknown) {
            // Handle both string errors and validation errors
            let errorMessage = "Something went wrong";
            
            if (err && typeof err === "object" && "response" in err) {
                const response = (err as { response: { data: { detail: string | Array<{ msg: string }> } } }).response;
                const detail = response?.data?.detail;
                
                if (Array.isArray(detail)) {
                    // Pydantic validation errors
                    errorMessage = detail.map((e: { msg: string }) => e.msg).join(", ");
                } else if (typeof detail === "string") {
                    errorMessage = detail;
                }
            }
            
            setError(errorMessage);
        } finally {
            setLoading(false);
        }
    };

    const handleModeSwitch = () => {
        setIsRegister(!isRegister);
        setError("");
        setValidationErrors([]);
        setEmail("");
        setPassword("");
        setConfirmPassword("");
    };

    return (
        <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-slate-50 via-blue-50/30 to-slate-100 dark:from-slate-950 dark:via-blue-950/10 dark:to-slate-900 p-4">
            <div className={`w-full transition-all duration-500 ${isRegister ? 'max-w-lg' : 'max-w-md'}`}>
                <Card className={`shadow-2xl border-2 transition-all duration-500 ${
                    isRegister 
                        ? 'border-green-200 dark:border-green-800' 
                        : 'border-blue-200 dark:border-blue-800'
                }`}>
                    <CardHeader className={`text-center space-y-4 pb-8 ${isRegister ? 'pt-8' : 'pt-6'}`}>
                        <div className={`mx-auto mb-2 flex items-center justify-center rounded-2xl shadow-lg animate-in zoom-in duration-500 ${
                            isRegister 
                                ? 'h-14 w-14 bg-gradient-to-br from-green-500 to-green-600 shadow-green-500/30' 
                                : 'h-16 w-16 bg-gradient-to-br from-primary to-primary/80 shadow-primary/30'
                        }`}>
                            <MessageSquare className={isRegister ? 'h-7 w-7 text-white' : 'h-8 w-8 text-white'} />
                        </div>
                        <div className="space-y-2">
                            <CardTitle className={`font-bold bg-gradient-to-r bg-clip-text text-transparent transition-all duration-500 ${
                                isRegister 
                                    ? 'text-2xl from-green-700 to-green-500 dark:from-green-400 dark:to-green-200' 
                                    : 'text-3xl from-slate-900 to-slate-700 dark:from-slate-100 dark:to-slate-300'
                            }`}>
                                {isRegister ? "Create Your Account" : "Welcome Back"}
                            </CardTitle>
                            <CardDescription className="text-base">
                                {isRegister
                                    ? "Join us and start chatting with AI today"
                                    : "Sign in to continue your conversations"}
                            </CardDescription>
                        </div>
                    </CardHeader>
                    <CardContent className="pb-8">
                        <form onSubmit={handleSubmit} className="space-y-5">
                            {/* Server Error */}
                            {error && (
                                <div className="rounded-lg bg-destructive/10 border border-destructive/20 p-3 text-sm text-destructive animate-in fade-in slide-in-from-top-2 duration-300 flex items-start gap-2">
                                    <AlertCircle className="h-4 w-4 mt-0.5 flex-shrink-0" />
                                    <span>{error}</span>
                                </div>
                            )}

                            {/* Validation Errors */}
                            {validationErrors.length > 0 && (
                                <div className="rounded-lg bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 p-3 text-sm text-yellow-800 dark:text-yellow-200 animate-in fade-in slide-in-from-top-2 duration-300">
                                    <div className="font-semibold mb-2 flex items-center gap-2">
                                        <AlertCircle className="h-4 w-4" />
                                        Please fix the following:
                                    </div>
                                    <ul className="list-disc list-inside space-y-1 ml-1">
                                        {validationErrors.map((err, idx) => (
                                            <li key={idx}>{err}</li>
                                        ))}
                                    </ul>
                                </div>
                            )}

                            {/* Email Field */}
                            <div className="space-y-2">
                                <label className="text-sm font-semibold text-slate-700 dark:text-slate-300 flex items-center gap-2" htmlFor="email">
                                    Email Address
                                    {email && isValidEmail(email) && (
                                        <CheckCircle2 className="h-4 w-4 text-green-500" />
                                    )}
                                </label>
                                <Input
                                    id="email"
                                    type="email"
                                    placeholder="you@example.com"
                                    value={email}
                                    onChange={(e) => {
                                        setEmail(e.target.value);
                                        setValidationErrors([]);
                                    }}
                                    required
                                    className={`h-11 border-slate-300 dark:border-slate-600 focus-visible:ring-primary shadow-sm transition-all ${
                                        email && !isValidEmail(email) 
                                            ? 'border-red-400 focus-visible:ring-red-400' 
                                            : email && isValidEmail(email) 
                                                ? 'border-green-400 focus-visible:ring-green-400' 
                                                : ''
                                    }`}
                                />
                            </div>

                            {/* Password Field */}
                            <div className="space-y-2">
                                <label className="text-sm font-semibold text-slate-700 dark:text-slate-300" htmlFor="password">
                                    Password {isRegister && <span className="text-xs text-slate-500">(min. 6 characters)</span>}
                                </label>
                                <Input
                                    id="password"
                                    type="password"
                                    placeholder="••••••••"
                                    value={password}
                                    onChange={(e) => {
                                        setPassword(e.target.value);
                                        setValidationErrors([]);
                                    }}
                                    required
                                    className="h-11 border-slate-300 dark:border-slate-600 focus-visible:ring-primary shadow-sm"
                                />
                                {/* Password Strength Indicator (Register only) */}
                                {isRegister && password && (
                                    <div className="space-y-2">
                                        <div className="flex items-center gap-2">
                                            <div className="flex-1 h-2 bg-slate-200 dark:bg-slate-700 rounded-full overflow-hidden">
                                                <div 
                                                    className={`h-full transition-all duration-300 ${passwordStrength.color}`}
                                                    style={{ width: `${(passwordStrength.score / 5) * 100}%` }}
                                                />
                                            </div>
                                            <Badge 
                                                variant="secondary" 
                                                className={`text-xs ${
                                                    passwordStrength.score <= 1 ? 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-300' :
                                                    passwordStrength.score <= 3 ? 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/30 dark:text-yellow-300' :
                                                    'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-300'
                                                }`}
                                            >
                                                {passwordStrength.label}
                                            </Badge>
                                        </div>
                                        <p className="text-xs text-slate-500 dark:text-slate-400">
                                            Use uppercase, lowercase, digit & special character (!@#$%...)
                                        </p>
                                    </div>
                                )}
                            </div>

                            {/* Confirm Password (Register only) */}
                            {isRegister && (
                                <div className="space-y-2">
                                    <label className="text-sm font-semibold text-slate-700 dark:text-slate-300 flex items-center gap-2" htmlFor="confirmPassword">
                                        Confirm Password
                                        {confirmPassword && password === confirmPassword && (
                                            <CheckCircle2 className="h-4 w-4 text-green-500" />
                                        )}
                                    </label>
                                    <Input
                                        id="confirmPassword"
                                        type="password"
                                        placeholder="••••••••"
                                        value={confirmPassword}
                                        onChange={(e) => {
                                            setConfirmPassword(e.target.value);
                                            setValidationErrors([]);
                                        }}
                                        required
                                        className={`h-11 border-slate-300 dark:border-slate-600 focus-visible:ring-primary shadow-sm transition-all ${
                                            confirmPassword && password !== confirmPassword 
                                                ? 'border-red-400 focus-visible:ring-red-400' 
                                                : confirmPassword && password === confirmPassword 
                                                    ? 'border-green-400 focus-visible:ring-green-400' 
                                                    : ''
                                        }`}
                                    />
                                    {confirmPassword && password !== confirmPassword && (
                                        <p className="text-xs text-red-500 flex items-center gap-1">
                                            <AlertCircle className="h-3 w-3" />
                                            Passwords don't match
                                        </p>
                                    )}
                                </div>
                            )}

                            {/* Submit Button */}
                            <Button 
                                type="submit" 
                                className={`w-full h-12 text-base shadow-lg hover:shadow-xl transition-all ${
                                    isRegister 
                                        ? 'bg-gradient-to-r from-green-500 to-green-600 hover:from-green-600 hover:to-green-700' 
                                        : ''
                                }`}
                                disabled={loading}
                            >
                                {loading
                                    ? "Loading..."
                                    : isRegister
                                        ? "Create Account →"
                                        : "Sign In →"}
                            </Button>

                            {/* Mode Switch */}
                            <div className={`text-center pt-2 transition-all duration-300 ${
                                isRegister ? 'border-t border-slate-200 dark:border-slate-700 pt-4' : ''
                            }`}>
                                <p className="text-sm text-slate-600 dark:text-slate-400 mb-2">
                                    {isRegister ? "Already have an account?" : "Don't have an account?"}
                                </p>
                                <button
                                    type="button"
                                    onClick={handleModeSwitch}
                                    className={`font-semibold hover:underline underline-offset-4 cursor-pointer transition-all text-base ${
                                        isRegister 
                                            ? 'text-blue-600 dark:text-blue-400' 
                                            : 'text-green-600 dark:text-green-400'
                                    }`}
                                >
                                    {isRegister ? "Sign In Instead" : "Create New Account"}
                                </button>
                            </div>
                        </form>
                    </CardContent>
                </Card>
                <p className="text-center text-xs text-slate-500 dark:text-slate-400 mt-6">
                    Powered by Ollama • qwen2.5:1.5b
                </p>
            </div>
        </div>
    );
}
