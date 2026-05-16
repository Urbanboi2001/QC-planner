import React, { createContext, useContext, useState } from 'react';

export interface User {
    username: string;
    role: string;
}

interface AuthContextType {
    user: User | null;
    token: string | null;
    login: (token: string, user: User) => void;
    logout: () => void;
}

const AuthContext = createContext<AuthContextType | null>(null);

export const useAuth = () => {
    const context = useContext(AuthContext);
    if (!context) throw new Error("useAuth must be used within an AuthProvider");
    return context;
};

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
    const [token, setToken] = useState<string | null>(() => {
        try {
            return localStorage.getItem('qc_token');
        } catch (e) {
            return null;
        }
    });
    const [user, setUser] = useState<User | null>(() => {
        try {
            const savedUser = localStorage.getItem('qc_user');
            if (savedUser) {
                return JSON.parse(savedUser);
            }
        } catch (e) {
            console.error("Auth initialization failed", e);
        }
        return null;
    });

    const login = (newToken: string, newUser: User) => {
        localStorage.setItem('qc_token', newToken);
        localStorage.setItem('qc_user', JSON.stringify(newUser));
        setToken(newToken);
        setUser(newUser);
    };

    const logout = () => {
        localStorage.removeItem('qc_token');
        localStorage.removeItem('qc_user');
        setToken(null);
        setUser(null);
    };

    return (
        <AuthContext.Provider value={{ user, token, login, logout }}>
            {children}
        </AuthContext.Provider>
    );
};
