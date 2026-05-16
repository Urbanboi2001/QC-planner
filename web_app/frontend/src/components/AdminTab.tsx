import React, { useEffect, useState } from 'react';
import { Box, Card, Typography, TextField, Button, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Select, MenuItem, FormControl, InputLabel, IconButton } from '@mui/material';
import DeleteIcon from '@mui/icons-material/Delete';
import LockResetIcon from '@mui/icons-material/LockReset';
import { authApi } from '../api';
import { useAuth } from '../AuthContext';

export const AdminTab = () => {
    const { user } = useAuth();
    const [users, setUsers] = useState<any[]>([]);
    const [username, setUsername] = useState('');
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [role, setRole] = useState('Analyst');

    const loadUsers = async () => {
        try {
            const data = await authApi.getUsers();
            setUsers(data);
        } catch (e) {
            console.error("Failed to load users", e);
        }
    };

    useEffect(() => {
        loadUsers();
    }, []);

    const handleCreate = async (e: React.FormEvent) => {
        e.preventDefault();
        try {
            await authApi.createUser({ username, email: email || undefined, password, role });
            setUsername('');
            setEmail('');
            setPassword('');
            loadUsers();
        } catch (e: any) {
            alert(e.response?.data?.detail || "Failed to create user");
        }
    };

    const handleDelete = async (id: number) => {
        if (!window.confirm("Are you sure you want to delete this user?")) return;
        try {
            await authApi.deleteUser(id);
            loadUsers();
        } catch (e: any) {
            alert(e.response?.data?.detail || "Failed to delete user");
        }
    };

    const handleAdminReset = async (id: number, username: string) => {
        const newPassword = window.prompt(`Enter new password for ${username}:`);
        if (!newPassword) return;
        try {
            await authApi.adminResetPassword(id, newPassword);
            alert(`Password for ${username} was successfully updated.`);
        } catch (e: any) {
            alert(e.response?.data?.detail || "Failed to reset password");
        }
    };

    if (user?.role !== 'Admin') {
        return <Typography color="error">UNAUTHORIZED</Typography>;
    }

    return (
        <Box sx={{ display: 'flex', gap: 4 }}>
            <Card sx={{ p: 4, width: 400, height: 'fit-content' }}>
                <Typography variant="h6" fontWeight="bold" mb={2}>Create New User</Typography>
                <form onSubmit={handleCreate} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                    <TextField label="Username" required value={username} onChange={e => setUsername(e.target.value)} />
                    <TextField label="Email (Optional)" type="email" value={email} onChange={e => setEmail(e.target.value)} />
                    <TextField label="Password" type="password" required value={password} onChange={e => setPassword(e.target.value)} />
                    <FormControl>
                        <InputLabel>Role</InputLabel>
                        <Select value={role} label="Role" onChange={e => setRole(e.target.value)}>
                            <MenuItem value="Analyst">Analyst</MenuItem>
                            <MenuItem value="Planner">Planner</MenuItem>
                            <MenuItem value="Admin">Admin</MenuItem>
                        </Select>
                    </FormControl>
                    <Button type="submit" variant="contained">Add User</Button>
                </form>
            </Card>

            <Card sx={{ flex: 1, p: 2 }}>
                <Typography variant="h6" fontWeight="bold" mb={2}>Active Users</Typography>
                <TableContainer>
                    <Table>
                        <TableHead>
                            <TableRow>
                                <TableCell>ID</TableCell>
                                <TableCell>Username</TableCell>
                                <TableCell>Role</TableCell>
                                <TableCell align="right">Actions</TableCell>
                            </TableRow>
                        </TableHead>
                        <TableBody>
                            {users.map(u => (
                                <TableRow key={u.id}>
                                    <TableCell>{u.id}</TableCell>
                                    <TableCell>{u.username}</TableCell>
                                    <TableCell>{u.role}</TableCell>
                                    <TableCell align="right">
                                        <IconButton color="warning" onClick={() => handleAdminReset(u.id, u.username)} title="Reset Password">
                                            <LockResetIcon />
                                        </IconButton>
                                        <IconButton color="error" onClick={() => handleDelete(u.id)} title="Delete User">
                                            <DeleteIcon />
                                        </IconButton>
                                    </TableCell>
                                </TableRow>
                            ))}
                        </TableBody>
                    </Table>
                </TableContainer>
            </Card>
        </Box>
    );
};
