import React, { useState, useEffect } from 'react';
import { Box, Card, Typography, TextField, Button, Alert, Link } from '@mui/material';
import { authApi } from '../api';
import { useAuth } from '../AuthContext';

export const LoginScreen = () => {
    const { login } = useAuth();
    const [view, setView] = useState<'login' | 'forgot' | 'reset'>('login');
    const [token, setToken] = useState('');
    const [username, setUsername] = useState('');
    const [password, setPassword] = useState('');
    const [email, setEmail] = useState('');
    const [newPassword, setNewPassword] = useState('');
    const [error, setError] = useState('');
    const [message, setMessage] = useState('');

    useEffect(() => {
        const searchParams = new URLSearchParams(window.location.search);
        const resetToken = searchParams.get('reset_token');
        if (resetToken) {
            setToken(resetToken);
            setView('reset');
        }
    }, []);

    const handleLogin = async (e: React.FormEvent) => {
        e.preventDefault();
        setError('');
        setMessage('');
        try {
            const params = new URLSearchParams();
            params.append('username', username);
            params.append('password', password);

            const res = await authApi.login(params);
            
            if (res.access_token && res.role && res.username) {
                login(res.access_token, { username: res.username, role: res.role });
            } else {
                console.error("Login response missing fields:", res);
                setError("Invalid response from server. Missing required fields.");
            }
        } catch (err: any) {
            setError(err.response?.data?.detail || "Failed to log in.");
        }
    };

    const handleForgot = async (e: React.FormEvent) => {
        e.preventDefault();
        setError('');
        setMessage('');
        try {
            const res = await authApi.forgotPassword(email);
            setMessage(res.message || "Reset link sent if email exists.");
        } catch (err: any) {
            setError(err.response?.data?.detail || "Failed to request reset.");
        }
    };

    const handleReset = async (e: React.FormEvent) => {
        e.preventDefault();
        setError('');
        setMessage('');
        try {
            const res = await authApi.resetPassword(token, newPassword);
            setMessage(res.message || "Password updated successfully. You can now log in.");
            setTimeout(() => {
                window.location.href = "/";
            }, 2000);
        } catch (err: any) {
            setError(err.response?.data?.detail || "Failed to reset password.");
        }
    };

    return (
        <Box sx={{ width: '100vw', height: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', bgcolor: '#f0f4f8' }}>
            <Card sx={{ p: 4, width: 400, display: 'flex', flexDirection: 'column', gap: 3, boxShadow: 3, borderRadius: 2 }}>
                <Typography variant="h5" fontWeight="bold" textAlign="center" color="primary.main">
                    QC Planner Matrix
                </Typography>

                {error && <Alert severity="error">{error}</Alert>}
                {message && <Alert severity="success">{message}</Alert>}

                {view === 'login' && (
                    <form onSubmit={handleLogin} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                        <TextField label="Username" variant="outlined" fullWidth value={username} onChange={(e) => setUsername(e.target.value)} />
                        <TextField label="Password" type="password" variant="outlined" fullWidth value={password} onChange={(e) => setPassword(e.target.value)} />
                        <Button type="submit" variant="contained" size="large" fullWidth sx={{ mt: 2 }}>Sign In</Button>
                        <Typography textAlign="center">
                            <Link component="button" variant="body2" onClick={(e) => { e.preventDefault(); setView('forgot'); setError(''); setMessage(''); }}>Forgot Password?</Link>
                        </Typography>
                    </form>
                )}

                {view === 'forgot' && (
                    <form onSubmit={handleForgot} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                        <Typography variant="body2" textAlign="center" color="text.secondary">Enter your email to receive a password reset link.</Typography>
                        <TextField label="Email" type="email" variant="outlined" fullWidth value={email} onChange={(e) => setEmail(e.target.value)} required />
                        <Button type="submit" variant="contained" size="large" fullWidth sx={{ mt: 2 }}>Send Reset Link</Button>
                        <Button variant="text" onClick={() => { setView('login'); setError(''); setMessage(''); }}>Back to Login</Button>
                    </form>
                )}

                {view === 'reset' && (
                    <form onSubmit={handleReset} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                        <Typography variant="body2" textAlign="center" color="text.secondary">Enter your new password below.</Typography>
                        <TextField label="New Password" type="password" variant="outlined" fullWidth value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required />
                        <Button type="submit" variant="contained" size="large" fullWidth sx={{ mt: 2 }}>Reset Password</Button>
                        <Button variant="text" onClick={() => { window.location.href = "/"; }}>Back to Login</Button>
                    </form>
                )}
            </Card>
        </Box>
    );
};
