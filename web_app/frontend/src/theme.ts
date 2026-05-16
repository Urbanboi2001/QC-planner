import { createTheme } from '@mui/material/styles';

export const theme = createTheme({
    palette: {
        primary: {
            main: '#4648d4', // From stitch "primary"
            light: '#6063ee',
            dark: '#2f2ebe',
            contrastText: '#ffffff',
        },
        secondary: {
            main: '#575992', // From stitch "secondary"
        },
        background: {
            default: '#f8f9ff', // Body background
            paper: '#ffffff',   // Cards and tables
        },
        text: {
            primary: '#0d1c2f',
            secondary: '#464554',
        },
        error: {
            main: '#ba1a1a',
        },
        warning: {
            main: '#b55d00', // tertiary container
        },
        success: {
            main: '#16a34a',
        },
    },
    typography: {
        fontFamily: '"Inter", "Segoe UI", "Roboto", "Helvetica", "Arial", sans-serif',
        button: {
            textTransform: 'none', // Don't auto-uppercase buttons
            fontWeight: 'bold',
        },
    },
    shape: {
        borderRadius: 8, // 0.5rem is often used
    },
    components: {
        MuiButton: {
            styleOverrides: {
                root: {
                    borderRadius: 8,
                    padding: '8px 16px',
                    boxShadow: 'none',
                    '&:hover': {
                        boxShadow: 'none',
                    },
                },
                contained: {
                    boxShadow: '0px 4px 12px rgba(70, 72, 212, 0.2)',
                },
            },
        },
        MuiCard: {
            styleOverrides: {
                root: {
                    borderRadius: 12,
                    boxShadow: '0px 4px 24px rgba(13, 28, 47, 0.03)',
                    border: '1px solid #e2e8f0', // outline-variant/10 approx
                },
            },
        },
        MuiPaper: {
            styleOverrides: {
                root: {
                    backgroundImage: 'none',
                }
            }
        },
        MuiTableCell: {
            styleOverrides: {
                root: {
                    borderBottom: '1px solid #f1f5f9', // Very subtle inner borders
                    padding: '12px 16px',
                },
                head: {
                    fontWeight: 'bold',
                    color: '#464554',
                    textTransform: 'uppercase',
                    fontSize: '0.625rem', // 10px from stitch
                    letterSpacing: '0.1em',
                    backgroundColor: '#eff4ff', // surface-container-low
                },
            },
        },
        MuiTableRow: {
            styleOverrides: {
                root: {
                    '&:hover': {
                        backgroundColor: '#dde9ff !important', // hover state approximation
                    },
                },
            },
        },
    },
});
